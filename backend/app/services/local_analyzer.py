"""Deep local AST + multi-language static analyzer and grounded offline chat engine.

Provides zero-setup, deterministic code & PR diff analysis whenever no external LLM API key
is configured (or as a graceful fallback if an upstream LLM request fails).
"""

from __future__ import annotations

import ast
import re
from collections.abc import Iterable

from app.schemas import AnalysisResult, StructuredFindingDraft

SEVERITY_PENALTY = {
    "critical": 22,
    "high": 14,
    "medium": 8,
    "low": 3,
    "info": 1,
}

SECRET_REGEX = re.compile(
    r"""(?i)(api[_-]?key|secret|password|passwd|token|private[_-]?key|aws_secret)\s*[:=]\s*["'][A-Za-z0-9_\-./+]{8,}["']"""
)
SQL_CONCAT_REGEX = re.compile(
    r"""(?i)(execute|query|raw|cursor\.execute)\s*\(\s*(f["']|["'][^"']*["']\s*[%+]|.*\+\s*\w+)"""
)
SQL_INTERPOLATION_REGEX = re.compile(
    r"""(?i)(SELECT|INSERT|UPDATE|DELETE)\s+.*(\$\{|\{\s*\w+\s*\}|%s\s*%\s*|["']\s*\+)"""
)
XSS_REGEX = re.compile(r"""dangerouslySetInnerHTML|\.innerHTML\s*=|document\.write\s*\(""")
EVAL_REGEX = re.compile(r"""\b(eval|exec)\s*\(|new\s+Function\s*\(""")
SHELL_TRUE_REGEX = re.compile(r"""shell\s*=\s*True""")
WEAK_HASH_REGEX = re.compile(r"""\b(md5|sha1)\s*\(|MessageDigest\.getInstance\(\s*["'](MD5|SHA-1)["']\s*\)""")
VERIFY_FALSE_REGEX = re.compile(r"""verify\s*=\s*False|rejectUnauthorized\s*:\s*false""")
BROAD_EXCEPT_REGEX = re.compile(r"""^\s*except\s*:|^\s*except\s+Exception\s*:\s*$""")
EMPTY_CATCH_REGEX = re.compile(r"""catch\s*\([^)]*\)\s*\{\s*\}""")
CONSOLE_PRINT_REGEX = re.compile(r"""^\s*(console\.log|System\.out\.println)\s*\(""")
TODO_REGEX = re.compile(r"""(?:#|//|/\*)\s*(TODO|FIXME|HACK|XXX)\b[:\s-]*(.*)""")
ANY_TYPE_REGEX = re.compile(r""":\s*any\b|\bas\s+any\b""")
EQ_EQ_REGEX = re.compile(r"""[^=!]==[^=]""")
SELECT_STAR_REGEX = re.compile(r"""(?i)\bSELECT\s+\*\s+FROM\b""")
N_PLUS_ONE_LOOP_REGEX = re.compile(r"""(?i)\b(for|while)\b""")
AWAIT_CALL_REGEX = re.compile(r"""\bawait\b|\.(find|findOne|get|query|execute|fetch)\s*\(""")
USE_EFFECT_REGEX = re.compile(r"""useEffect\s*\(\s*\(\s*\)\s*=>""")
CORS_WILDCARD_REGEX = re.compile(r"""allow_origins\s*=\s*\[\s*["']\*["']\s*\]|Access-Control-Allow-Origin["']?\s*[:,]\s*["']\*["']""")
HARDCODED_JWT_REGEX = re.compile(r"""eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}""")
SYNTAX_NO_TIMEOUT_HTTP = re.compile(r"""\b((?:requests|httpx)\.(?:get|post|put|delete|patch))\s*\(([^)]*)\)""")
VAR_JS_REGEX = re.compile(r"""^\s*var\s+[A-Za-z_$]""")
SYNC_FS_REGEX = re.compile(r"""\b(readFileSync|writeFileSync|existsSync|mkdirSync)\s*\(""")


def _extract_snippet(lines: list[str], line_no: int | None, context: int = 1) -> str | None:
    if not line_no or line_no < 1 or line_no > len(lines):
        return None
    start = max(0, line_no - 1 - context)
    end = min(len(lines), line_no + context)
    return "\n".join(f"{idx + 1}: {lines[idx]}" for idx in range(start, end))


def _added_lines_from_diff(code: str) -> list[tuple[int, str]]:
    """Return (diff_line_index_1based, cleaned_line) for added lines in a unified diff."""
    result: list[tuple[int, str]] = []
    for idx, line in enumerate(code.splitlines(), start=1):
        if line.startswith("+++") or line.startswith("---"):
            continue
        if line.startswith("+"):
            result.append((idx, line[1:]))
    return result


def _inspect_python_ast(code: str, lines: list[str]) -> list[StructuredFindingDraft]:
    findings: list[StructuredFindingDraft] = []
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        findings.append(
            StructuredFindingDraft(
                rule_id="PY-SYNTAX-001",
                severity="high",
                category="bug",
                title="Python syntax error detected",
                description=f"The parser could not compile this file: {exc.msg}.",
                line_start=exc.lineno,
                line_end=exc.lineno,
                snippet=_extract_snippet(lines, exc.lineno),
                suggestion="Fix the syntax issue before merging or running static checks.",
                confidence=99,
            )
        )
        return findings

    for node in ast.walk(tree):
        # Mutable default arguments
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for default in [*node.args.defaults, *node.args.kw_defaults]:
                if isinstance(default, (ast.List, ast.Dict, ast.Set)):
                    findings.append(
                        StructuredFindingDraft(
                            rule_id="PY-BUG-002",
                            severity="high",
                            category="bug",
                            title=f"Mutable default argument in `{node.name}()`",
                            description=(
                                "Default lists, dicts, or sets are created once at function definition "
                                "time and shared across calls, causing subtle state leakage bugs."
                            ),
                            line_start=node.lineno,
                            line_end=node.lineno,
                            snippet=_extract_snippet(lines, node.lineno),
                            suggestion="Default the parameter to `None` and initialize the container inside the function body.",
                            patch_code=f"def {node.name}(..., items: list | None = None):\n    items = [] if items is None else items",
                            confidence=96,
                        )
                    )
                    break

            # Long function check
            end_line = getattr(node, "end_lineno", node.lineno) or node.lineno
            fn_len = end_line - node.lineno + 1
            if fn_len > 55:
                findings.append(
                    StructuredFindingDraft(
                        rule_id="PY-MAINT-001",
                        severity="medium",
                        category="maintainability",
                        title=f"Function `{node.name}()` is {fn_len} lines long",
                        description="Overly long functions reduce readability, increase cyclomatic complexity, and are harder to unit-test.",
                        line_start=node.lineno,
                        line_end=end_line,
                        snippet=_extract_snippet(lines, node.lineno),
                        suggestion="Extract cohesive sub-steps (validation, IO, transformation) into focused helper functions.",
                        confidence=82,
                    )
                )

            # Deeply nested control flow
            max_depth = _max_nesting_depth(node)
            if max_depth >= 4:
                findings.append(
                    StructuredFindingDraft(
                        rule_id="PY-MAINT-002",
                        severity="medium",
                        category="maintainability",
                        title=f"Deep nesting (depth {max_depth}) inside `{node.name}()`",
                        description="Deeply nested branches make edge cases harder to reason about and test reliably.",
                        line_start=node.lineno,
                        line_end=end_line,
                        snippet=_extract_snippet(lines, node.lineno),
                        suggestion="Use early returns / guard clauses to flatten the happy path.",
                        confidence=86,
                    )
                )

            # Missing return type annotation on public functions
            if not node.name.startswith("_") and node.returns is None and len(node.args.args) > 0:
                findings.append(
                    StructuredFindingDraft(
                        rule_id="PY-STYLE-001",
                        severity="info",
                        category="style",
                        title=f"Missing return type hint on `{node.name}()`",
                        description="Explicit return annotations improve IDE autocomplete, OpenAPI generation, and mypy/pyright safety.",
                        line_start=node.lineno,
                        line_end=node.lineno,
                        snippet=_extract_snippet(lines, node.lineno),
                        suggestion=f"Add an explicit return type annotation to `{node.name}()`.",
                        confidence=75,
                    )
                )

        # Bare except or silent pass handler
        if isinstance(node, ast.ExceptHandler):
            is_bare = node.type is None
            swallows = len(node.body) == 1 and isinstance(node.body[0], ast.Pass)
            if is_bare or swallows:
                findings.append(
                    StructuredFindingDraft(
                        rule_id="PY-BUG-003",
                        severity="high" if is_bare else "medium",
                        category="bug",
                        title="Bare or silently swallowed exception handler",
                        description=(
                            "Catching all exceptions without re-raising or logging hides failures "
                            "(including KeyboardInterrupt/SystemExit for bare `except:`) and makes debugging difficult."
                        ),
                        line_start=node.lineno,
                        line_end=node.lineno,
                        snippet=_extract_snippet(lines, node.lineno),
                        suggestion="Catch specific exception types and log structured context or re-raise.",
                        patch_code="except ValueError as exc:\n    logger.warning('Invalid input: %s', exc)\n    raise",
                        confidence=94,
                    )
                )

        # Unsafe pickle / yaml.load
        if isinstance(node, ast.Call):
            call_name = _dotted_name(node.func)
            if call_name in {"pickle.loads", "pickle.load"}:
                findings.append(
                    StructuredFindingDraft(
                        rule_id="SEC-DESER-001",
                        severity="critical",
                        category="security",
                        title=f"Unsafe deserialization via `{call_name}()`",
                        description="Unpickling untrusted bytes can execute arbitrary OS commands during deserialization.",
                        line_start=node.lineno,
                        line_end=node.lineno,
                        snippet=_extract_snippet(lines, node.lineno),
                        suggestion="Replace `pickle` with JSON, MessagePack, or a validated Pydantic schema.",
                        patch_code="import json\npayload = json.loads(raw_bytes.decode('utf-8'))",
                        confidence=97,
                    )
                )
            elif call_name == "yaml.load":
                has_safe_loader = any(
                    kw.arg == "Loader" and "Safe" in ast.unparse(kw.value)
                    for kw in node.keywords
                )
                if not has_safe_loader:
                    findings.append(
                        StructuredFindingDraft(
                            rule_id="SEC-DESER-002",
                            severity="high",
                            category="security",
                            title="Unsafe `yaml.load()` without `SafeLoader`",
                            description="`yaml.load()` can construct arbitrary Python objects unless restricted to `SafeLoader`.",
                            line_start=node.lineno,
                            line_end=node.lineno,
                            snippet=_extract_snippet(lines, node.lineno),
                            suggestion="Use `yaml.safe_load(...)` instead.",
                            patch_code="data = yaml.safe_load(stream)",
                            confidence=95,
                        )
                    )
            elif call_name == "time.sleep":
                findings.append(
                    StructuredFindingDraft(
                        rule_id="PERF-ASYNC-001",
                        severity="medium",
                        category="performance",
                        title="Blocking `time.sleep()` call detected",
                        description="Inside async web services or worker loops, `time.sleep()` stalls the entire event loop thread.",
                        line_start=node.lineno,
                        line_end=node.lineno,
                        snippet=_extract_snippet(lines, node.lineno),
                        suggestion="Use `await asyncio.sleep(...)` inside async functions.",
                        patch_code="await asyncio.sleep(seconds)",
                        confidence=80,
                    )
                )

    return findings


def _dotted_name(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        parent = _dotted_name(node.value)
        return f"{parent}.{node.attr}" if parent else node.attr
    return ""


def _max_nesting_depth(node: ast.AST, depth: int = 0) -> int:
    branch_nodes = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.With, ast.AsyncWith, ast.Try)
    current = depth
    for child in ast.iter_child_nodes(node):
        if isinstance(child, branch_nodes):
            current = max(current, _max_nesting_depth(child, depth + 1))
        else:
            current = max(current, _max_nesting_depth(child, depth))
    return current


def _dedupe_findings(findings: Iterable[StructuredFindingDraft]) -> list[StructuredFindingDraft]:
    seen: set[tuple[str, int | None]] = set()
    unique: list[StructuredFindingDraft] = []
    for item in findings:
        key = (item.rule_id, item.line_start)
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return unique


def _compute_scores(findings: list[StructuredFindingDraft]) -> tuple[int, int, int, int, str, str]:
    sec = 100
    perf = 100
    maint = 100
    for f in findings:
        penalty = SEVERITY_PENALTY.get(f.severity, 4)
        if f.category == "security":
            sec -= penalty
        elif f.category == "performance":
            perf -= penalty
        elif f.category == "bug":
            sec -= round(penalty * 0.35)
            maint -= round(penalty * 0.65)
        else:
            maint -= penalty

    sec = max(12, min(100, sec))
    perf = max(18, min(100, perf))
    maint = max(18, min(100, maint))
    overall = max(10, min(100, round(sec * 0.45 + perf * 0.2 + maint * 0.35)))

    crit_count = sum(1 for f in findings if f.severity == "critical")
    high_count = sum(1 for f in findings if f.severity == "high")
    if crit_count >= 2:
        overall = min(overall, 42)
    elif crit_count == 1:
        overall = min(overall, 56)
    elif high_count >= 2:
        overall = min(overall, 68)
    elif high_count == 1:
        overall = min(overall, 78)

    if overall >= 90:
        grade = "A"
    elif overall >= 78:
        grade = "B"
    elif overall >= 62:
        grade = "C"
    elif overall >= 45:
        grade = "D"
    else:
        grade = "F"

    if crit_count > 0:
        risk = "critical"
    elif high_count > 0 or overall < 55:
        risk = "high"
    elif any(f.severity == "medium" for f in findings) or overall < 80:
        risk = "medium"
    else:
        risk = "low"

    return overall, sec, perf, maint, grade, risk


def analyze_locally(
    *,
    code: str,
    language: str,
    input_mode: str = "code",
    focus_areas: list[str] | None = None,
) -> AnalysisResult:
    """Run AST + heuristic static analysis across Python, JS/TS, Java, SQL, Go, and diffs."""
    focus = set(focus_areas or ["security", "performance", "quality", "bugs"])
    all_lines = code.splitlines()
    scan_lines: list[tuple[int, str]] = (
        _added_lines_from_diff(code)
        if input_mode == "diff"
        else list(enumerate(all_lines, start=1))
    )
    if input_mode == "diff" and not scan_lines:
        scan_lines = list(enumerate(all_lines, start=1))

    findings: list[StructuredFindingDraft] = []
    lang = language.lower()

    # Python AST checks when analyzing raw Python code
    if lang in {"python", "py"} and input_mode == "code":
        findings.extend(_inspect_python_ast(code, all_lines))

    # Line-level security, bug, performance, and maintainability checks
    in_loop_depth = 0
    for line_no, text in scan_lines:
        stripped = text.strip()
        if not stripped:
            continue

        if N_PLUS_ONE_LOOP_REGEX.search(stripped):
            in_loop_depth += 1
        elif in_loop_depth > 0 and (stripped == "}" or stripped.startswith("return ")):
            in_loop_depth = max(0, in_loop_depth - 1)

        if SECRET_REGEX.search(text) or HARDCODED_JWT_REGEX.search(text):
            findings.append(
                StructuredFindingDraft(
                    rule_id="SEC-SECRET-001",
                    severity="critical",
                    category="security",
                    title="Hardcoded credential or API secret detected",
                    description="Embedding secrets, API keys, or tokens directly in source code exposes them in git history and build artifacts.",
                    line_start=line_no,
                    line_end=line_no,
                    snippet=_extract_snippet(all_lines, line_no),
                    suggestion="Move this secret into environment variables or a secret manager and rotate the exposed credential immediately.",
                    patch_code='api_key = os.environ["API_KEY"]  # Load from environment / secret store',
                    confidence=95,
                )
            )

        if SQL_CONCAT_REGEX.search(text) or (SQL_INTERPOLATION_REGEX.search(text) and "?" not in text):
            findings.append(
                StructuredFindingDraft(
                    rule_id="SEC-SQLI-001",
                    severity="critical",
                    category="security",
                    title="Potential SQL injection via string interpolation",
                    description="Building SQL statements with f-strings, template literals, or concatenation lets untrusted input alter query structure.",
                    line_start=line_no,
                    line_end=line_no,
                    snippet=_extract_snippet(all_lines, line_no),
                    suggestion="Use parameterized queries / prepared statements with bound parameters.",
                    patch_code='cursor.execute("SELECT id, email FROM users WHERE email = %s", (email,))',
                    confidence=93,
                )
            )

        if XSS_REGEX.search(text):
            findings.append(
                StructuredFindingDraft(
                    rule_id="SEC-XSS-001",
                    severity="critical",
                    category="security",
                    title="Unsafe raw HTML injection (XSS risk)",
                    description="Injecting unsanitized HTML via `dangerouslySetInnerHTML`, `innerHTML`, or `document.write` enables cross-site scripting attacks.",
                    line_start=line_no,
                    line_end=line_no,
                    snippet=_extract_snippet(all_lines, line_no),
                    suggestion="Render plain text via framework escaping, or sanitize HTML explicitly with DOMPurify before rendering.",
                    patch_code="import DOMPurify from 'dompurify';\nconst safeHtml = DOMPurify.sanitize(untrustedHtml);",
                    confidence=94,
                )
            )

        if EVAL_REGEX.search(text):
            findings.append(
                StructuredFindingDraft(
                    rule_id="SEC-EVAL-001",
                    severity="critical",
                    category="security",
                    title="Dynamic code execution (`eval` / `exec` / `Function`)",
                    description="Executing dynamically constructed strings enables arbitrary code execution if any part of the input is user-controlled.",
                    line_start=line_no,
                    line_end=line_no,
                    snippet=_extract_snippet(all_lines, line_no),
                    suggestion="Replace with a safe parser (`json.loads`, `ast.literal_eval`, or an explicit dispatch map).",
                    confidence=96,
                )
            )

        if SHELL_TRUE_REGEX.search(text):
            findings.append(
                StructuredFindingDraft(
                    rule_id="SEC-CMD-001",
                    severity="high",
                    category="security",
                    title="Command injection risk (`shell=True`)",
                    description="Invoking subprocesses through a shell allows metacharacters in arguments to execute chained commands.",
                    line_start=line_no,
                    line_end=line_no,
                    snippet=_extract_snippet(all_lines, line_no),
                    suggestion="Pass command arguments as a list with `shell=False`.",
                    patch_code='subprocess.run(["git", "status", "--short"], check=True, shell=False)',
                    confidence=92,
                )
            )

        if WEAK_HASH_REGEX.search(text):
            findings.append(
                StructuredFindingDraft(
                    rule_id="SEC-CRYPTO-001",
                    severity="high",
                    category="security",
                    title="Weak cryptographic hash algorithm (MD5/SHA-1)",
                    description="MD5 and SHA-1 are vulnerable to collision and brute-force attacks and are unsafe for passwords or integrity signatures.",
                    line_start=line_no,
                    line_end=line_no,
                    snippet=_extract_snippet(all_lines, line_no),
                    suggestion="Use Argon2id / bcrypt for passwords and SHA-256 or SHA-512 for content digests.",
                    patch_code="digest = hashlib.sha256(payload.encode('utf-8')).hexdigest()",
                    confidence=91,
                )
            )

        if VERIFY_FALSE_REGEX.search(text):
            findings.append(
                StructuredFindingDraft(
                    rule_id="SEC-TLS-001",
                    severity="high",
                    category="security",
                    title="TLS certificate verification disabled",
                    description="Disabling SSL/TLS verification leaves outbound connections vulnerable to man-in-the-middle interception.",
                    line_start=line_no,
                    line_end=line_no,
                    snippet=_extract_snippet(all_lines, line_no),
                    suggestion="Keep TLS verification enabled and configure a trusted CA bundle if calling internal services.",
                    confidence=95,
                )
            )

        if CORS_WILDCARD_REGEX.search(text):
            findings.append(
                StructuredFindingDraft(
                    rule_id="SEC-CORS-001",
                    severity="medium",
                    category="security",
                    title="Overly permissive wildcard CORS policy",
                    description="Allowing `*` origins widens the attack surface for authenticated browser APIs.",
                    line_start=line_no,
                    line_end=line_no,
                    snippet=_extract_snippet(all_lines, line_no),
                    suggestion="Restrict `allow_origins` to an explicit allowlist loaded from environment configuration.",
                    confidence=85,
                )
            )

        if SELECT_STAR_REGEX.search(text):
            findings.append(
                StructuredFindingDraft(
                    rule_id="PERF-SQL-001",
                    severity="medium",
                    category="performance",
                    title="Unbounded `SELECT *` query",
                    description="Selecting every column increases network payload, breaks covering indexes, and risks leaking newly added sensitive columns.",
                    line_start=line_no,
                    line_end=line_no,
                    snippet=_extract_snippet(all_lines, line_no),
                    suggestion="Explicitly enumerate only the columns required by the caller.",
                    confidence=88,
                )
            )

        if in_loop_depth > 0 and AWAIT_CALL_REGEX.search(stripped) and not N_PLUS_ONE_LOOP_REGEX.search(stripped):
            findings.append(
                StructuredFindingDraft(
                    rule_id="PERF-LOOP-001",
                    severity="high",
                    category="performance",
                    title="Potential N+1 / sequential IO inside loop",
                    description="Performing database queries, network fetches, or awaited calls inside a loop scales linearly in latency and overloads downstream services.",
                    line_start=line_no,
                    line_end=line_no,
                    snippet=_extract_snippet(all_lines, line_no),
                    suggestion="Batch the lookup using `IN (...)` / bulk APIs, or run bounded concurrent tasks (`asyncio.gather` / `Promise.all`).",
                    confidence=78,
                )
            )

        http_match = SYNTAX_NO_TIMEOUT_HTTP.search(text)
        if http_match and "timeout" not in http_match.group(2):
            findings.append(
                StructuredFindingDraft(
                    rule_id="PERF-HTTP-001",
                    severity="medium",
                    category="performance",
                    title="Outbound HTTP request missing explicit timeout",
                    description="Without a timeout, a stalled upstream service can exhaust worker threads or async connection pools indefinitely.",
                    line_start=line_no,
                    line_end=line_no,
                    snippet=_extract_snippet(all_lines, line_no),
                    suggestion="Set a conservative connect/read timeout (e.g., `timeout=10.0`).",
                    patch_code=f"{http_match.group(1)}({http_match.group(2)}, timeout=10.0)",
                    confidence=87,
                )
            )

        if SYNC_FS_REGEX.search(text):
            findings.append(
                StructuredFindingDraft(
                    rule_id="PERF-IO-001",
                    severity="medium",
                    category="performance",
                    title="Synchronous filesystem call on JS/TS thread",
                    description="Synchronous file IO blocks the Node.js event loop and degrades concurrent request throughput.",
                    line_start=line_no,
                    line_end=line_no,
                    snippet=_extract_snippet(all_lines, line_no),
                    suggestion="Use async `fs/promises` APIs instead.",
                    confidence=86,
                )
            )

        if lang in {"typescript", "ts", "tsx"} and ANY_TYPE_REGEX.search(text):
            findings.append(
                StructuredFindingDraft(
                    rule_id="TS-TYPE-001",
                    severity="low",
                    category="maintainability",
                    title="Escape-hatch `any` type weakens type safety",
                    description="Using `any` disables compiler checks and allows runtime contract mismatches to slip into production.",
                    line_start=line_no,
                    line_end=line_no,
                    snippet=_extract_snippet(all_lines, line_no),
                    suggestion="Replace `any` with an explicit interface, generic parameter, or `unknown` with runtime narrowing.",
                    confidence=84,
                )
            )

        if lang in {"javascript", "js", "jsx", "typescript", "ts", "tsx"}:
            if VAR_JS_REGEX.search(text):
                findings.append(
                    StructuredFindingDraft(
                        rule_id="JS-STYLE-001",
                        severity="low",
                        category="style",
                        title="Legacy `var` declaration",
                        description="`var` is function-scoped and hoisted, which frequently leads to closure and shadowing bugs.",
                        line_start=line_no,
                        line_end=line_no,
                        snippet=_extract_snippet(all_lines, line_no),
                        suggestion="Use `const` by default, or `let` when reassignment is required.",
                        confidence=90,
                    )
                )
            if EQ_EQ_REGEX.search(text) and "===" not in text and "!==" not in text:
                findings.append(
                    StructuredFindingDraft(
                        rule_id="JS-BUG-001",
                        severity="low",
                        category="bug",
                        title="Loose equality operator (`==`) used",
                        description="Loose equality performs implicit type coercion (e.g., `0 == ''` is `true`).",
                        line_start=line_no,
                        line_end=line_no,
                        snippet=_extract_snippet(all_lines, line_no),
                        suggestion="Use strict equality (`===` / `!==`).",
                        confidence=84,
                    )
                )
            if EMPTY_CATCH_REGEX.search(text):
                findings.append(
                    StructuredFindingDraft(
                        rule_id="JS-BUG-002",
                        severity="medium",
                        category="bug",
                        title="Empty `catch` block silently discards errors",
                        description="Ignoring caught exceptions hides failures and breaks observability.",
                        line_start=line_no,
                        line_end=line_no,
                        snippet=_extract_snippet(all_lines, line_no),
                        suggestion="Log the error with context, rethrow, or surface a recoverable user state.",
                        confidence=92,
                    )
                )
            if USE_EFFECT_REGEX.search(text) and "AbortController" not in code and "fetch(" in code:
                findings.append(
                    StructuredFindingDraft(
                        rule_id="REACT-PERF-001",
                        severity="medium",
                        category="performance",
                        title="`useEffect` fetch lacks cleanup / `AbortController`",
                        description="Unmounted components or rapid prop changes can cause race conditions and stale state overwrites.",
                        line_start=line_no,
                        line_end=line_no,
                        snippet=_extract_snippet(all_lines, line_no),
                        suggestion="Pass an `AbortController` signal to `fetch` and abort inside the effect cleanup function.",
                        patch_code="const controller = new AbortController();\nfetch(url, { signal: controller.signal });\nreturn () => controller.abort();",
                        confidence=82,
                    )
                )

        if BROAD_EXCEPT_REGEX.search(text) and input_mode == "diff":
            findings.append(
                StructuredFindingDraft(
                    rule_id="PY-BUG-003",
                    severity="high",
                    category="bug",
                    title="Overly broad exception handler introduced in diff",
                    description="Catching `Exception` or bare `except:` masks programming errors and interrupts graceful shutdown.",
                    line_start=line_no,
                    line_end=line_no,
                    snippet=_extract_snippet(all_lines, line_no),
                    suggestion="Narrow the handler to expected exception classes and log structured details.",
                    confidence=90,
                )
            )

        if CONSOLE_PRINT_REGEX.search(text):
            findings.append(
                StructuredFindingDraft(
                    rule_id="STYLE-LOG-001",
                    severity="info",
                    category="style",
                    title="Debug logging call left in code",
                    description="Unstructured console/stdout calls clutter production logs and lack severity levels or trace IDs.",
                    line_start=line_no,
                    line_end=line_no,
                    snippet=_extract_snippet(all_lines, line_no),
                    suggestion="Remove temporary debug prints or replace with a structured logger.",
                    confidence=76,
                )
            )

        todo_match = TODO_REGEX.search(text)
        if todo_match:
            findings.append(
                StructuredFindingDraft(
                    rule_id="MAINT-TODO-001",
                    severity="info",
                    category="maintainability",
                    title=f"Open {todo_match.group(1)} comment tracked in code",
                    description=f"Pending work noted inline: {todo_match.group(2).strip() or 'Follow-up required.'}",
                    line_start=line_no,
                    line_end=line_no,
                    snippet=_extract_snippet(all_lines, line_no),
                    suggestion="Convert deferred work into a tracked GitHub issue and link it here.",
                    confidence=98,
                )
            )

    # Filter mildly by selected focus areas if user intentionally narrowed scope
    if focus and len(focus) < 5:
        allowed_categories: set[str] = set()
        if "security" in focus:
            allowed_categories.add("security")
        if "performance" in focus:
            allowed_categories.add("performance")
        if "bugs" in focus:
            allowed_categories.add("bug")
        if "quality" in focus or "architecture" in focus:
            allowed_categories.update({"maintainability", "style"})
        filtered = [f for f in findings if f.category in allowed_categories]
        if filtered:
            findings = filtered

    findings = _dedupe_findings(findings)
    severity_order = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}
    findings.sort(key=lambda item: (severity_order.get(item.severity, 5), item.line_start or 99999))

    overall, sec, perf, maint, grade, risk = _compute_scores(findings)

    if not findings:
        summary = (
            f"Clean {language.upper()} {input_mode} review! No security vulnerabilities, major bugs, or "
            "performance bottlenecks were detected by the AST & static rule engine. Keep up strong typing, "
            "parameterized queries, and automated tests."
        )
    else:
        crit = sum(1 for f in findings if f.severity == "critical")
        high = sum(1 for f in findings if f.severity == "high")
        med = sum(1 for f in findings if f.severity == "medium")
        top_titles = ", ".join(f.title for f in findings[:2])
        summary = (
            f"Detected {len(findings)} finding(s) across the {language.upper()} {input_mode} "
            f"({crit} critical, {high} high, {med} medium). Highest-priority items: {top_titles}. "
            f"Overall health score is {overall}/100 (Grade {grade}, {risk} risk)."
        )

    return AnalysisResult(
        summary=summary,
        overall_score=overall,
        security_score=sec,
        performance_score=perf,
        maintainability_score=maint,
        complexity_grade=grade,
        risk_level=risk,  # type: ignore[arg-type]
        findings=findings,
        provider_used="local",
        model_used="devlens-ast-heuristic-v1",
    )


def answer_question_locally(
    *,
    question: str,
    title: str,
    language: str,
    summary: str,
    overall_score: int,
    findings: list[dict],
) -> str:
    """Deterministic, review-grounded assistant reply used when no live LLM key is set."""
    q = question.lower()
    if not findings:
        return (
            f"For **{title}** ({language}, score **{overall_score}/100**), no open findings were flagged.\n\n"
            "Recommended next checks before merging:\n"
            "- Add targeted unit & edge-case tests for boundary inputs.\n"
            "- Verify observability (structured logs, error metrics, latency budgets).\n"
            "- Configure `GEMINI_API_KEY` or `OPENAI_API_KEY` in `backend/.env` for deep architectural LLM feedback."
        )

    if any(k in q for k in ("secur", "vulnerab", "inject", "xss", "secret", "auth")):
        sec = [f for f in findings if f["category"] == "security"]
        if not sec:
            return (
                f"No direct **security** vulnerabilities were flagged in **{title}**. "
                f"Your main opportunities are in `{findings[0]['category']}`: **{findings[0]['title']}**."
            )
        bullets = "\n".join(
            f"- **[{f['severity'].upper()}] {f['title']}** (line {f.get('line_start') or '—'}): {f['suggestion']}"
            for f in sec[:5]
        )
        return f"Here are the security findings in **{title}**:\n\n{bullets}\n\nAddress **critical** items first and add regression tests for each fix."

    if any(k in q for k in ("perf", "slow", "scale", "optim", "n+1", "latency")):
        perf = [f for f in findings if f["category"] == "performance"]
        if not perf:
            return (
                f"No major **performance** issues were detected in **{title}**. "
                "Consider profiling hot paths and caching read-heavy queries as traffic grows."
            )
        bullets = "\n".join(
            f"- **[{f['severity'].upper()}] {f['title']}** (line {f.get('line_start') or '—'}): {f['suggestion']}"
            for f in perf[:5]
        )
        return f"Performance improvements identified for **{title}**:\n\n{bullets}"

    if any(k in q for k in ("test", "pytest", "jest", "unit")):
        top = findings[:3]
        cases = "\n".join(
            f"- Verify protection against **{f['title']}** (line {f.get('line_start') or '—'})."
            for f in top
        )
        return (
            f"Suggested test plan for **{title}** ({language}):\n\n"
            f"{cases}\n"
            "- Add happy-path, empty/malformed input, and timeout/failure-path assertions.\n"
            "- Enforce these checks in CI via GitHub Actions on every PR."
        )

    if any(k in q for k in ("fix", "patch", "refactor", "rewrite", "example")):
        top_with_patch = [f for f in findings if f.get("patch_code")][:3]
        if top_with_patch:
            blocks = "\n\n".join(
                f"### {idx + 1}. {f['title']} (line {f.get('line_start') or '—'})\n"
                f"{f['suggestion']}\n```{language}\n{f['patch_code']}\n```"
                for idx, f in enumerate(top_with_patch)
            )
            return f"Priority remediation snippets for **{title}**:\n\n{blocks}"

    top_lines = "\n".join(
        f"{idx + 1}. **[{f['severity'].upper()}] {f['title']}** — line {f.get('line_start') or '—'}: {f['suggestion']}"
        for idx, f in enumerate(findings[:4])
    )
    return (
        f"Based on the review of **{title}** ({language}, score **{overall_score}/100**):\n\n"
        f"> {summary}\n\n"
        f"**Top action items:**\n{top_lines}\n\n"
        "_Tip: Add `GEMINI_API_KEY` or `OPENAI_API_KEY` in `backend/.env` to switch this chat to a live streaming LLM._"
    )
