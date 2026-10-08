"""
Executor Lambda
Trigger: invoked synchronously by the Orchestrator Lambda ONLY. A Lambda
resource policy (in Terraform) restricts InvokeFunction to the Orchestrator's
IAM role specifically - nothing else can call this function.

This is deliberately the most locked-down piece of the whole system, because
it's the only piece that runs code I did not write:
  - Zero AWS permissions beyond writing its own CloudWatch logs (no DynamoDB,
    no SSM, nothing to steal if it's compromised)
  - Sits in an isolated VPC subnet with no NAT gateway and no internet
    gateway, and a security group with NO egress rules at all
  - Static AST allowlist rejects disallowed imports, dunder attribute/name
    access, and dangerous builtins before any code runs
  - Exec'd with a restricted __builtins__ dict, so even code that slips past
    the AST check has almost nothing dangerous available at runtime
  - Per-test-case CPU timeout via SIGALRM, independent of the overall Lambda
    timeout, so one runaway test can't burn the whole invocation

"""

import ast
import builtins as _builtins_module
import contextlib
import io
import signal
import time

ALLOWED_IMPORTS = {"math", "itertools", "functools", "collections", "re", "typing", "string"}

BLOCKED_CALL_NAMES = {
    "eval", "exec", "compile", "__import__", "open", "breakpoint",
    "globals", "locals", "vars", "getattr", "setattr", "delattr", "exit",
    "quit", "help", "memoryview",
}

SAFE_BUILTIN_NAMES = [
    "abs", "all", "any", "bool", "dict", "enumerate", "filter", "float",
    "int", "isinstance", "len", "list", "map", "max", "min", "pow", "print",
    "range", "repr", "reversed", "round", "set", "sorted", "str", "sum",
    "tuple", "zip", "frozenset", "input",
    "TypeError", "ValueError", "IndexError", "KeyError", "StopIteration",
    "ZeroDivisionError", "AttributeError", "Exception", "ArithmeticError",
    "OverflowError", "RecursionError",
]
SAFE_BUILTINS = {name: getattr(_builtins_module, name) for name in SAFE_BUILTIN_NAMES}


class SandboxViolation(Exception):
    pass


class _ExecutionTimeout(Exception):
    pass


def _check_ast(code):
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        raise SandboxViolation(f"Syntax error: {e}")

    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            module = node.module if isinstance(node, ast.ImportFrom) else None
            names = [module] if module else [alias.name for alias in node.names]
            for name in names:
                root = (name or "").split(".")[0]
                if root not in ALLOWED_IMPORTS:
                    raise SandboxViolation(f"Import not allowed: {name}")

        if isinstance(node, ast.Attribute) and node.attr.startswith("__") and node.attr.endswith("__"):
            raise SandboxViolation(f"Dunder attribute access not allowed: .{node.attr}")

        if isinstance(node, ast.Name) and node.id.startswith("__") and node.id.endswith("__"):
            raise SandboxViolation(f"Dunder name not allowed: {node.id}")

        if isinstance(node, ast.Call):
            fn = node.func
            fn_name = fn.id if isinstance(fn, ast.Name) else getattr(fn, "attr", None)
            if fn_name in BLOCKED_CALL_NAMES:
                raise SandboxViolation(f"Call not allowed: {fn_name}")

    return tree


def _alarm_handler(signum, frame):
    raise _ExecutionTimeout("execution timed out")


def _run_one_test(func, test_case, per_case_timeout_seconds, sandbox_globals):
    args = test_case["input"]
    expected = test_case["expected"]

    # If the test case provides an 'input_stream', mock builtins.input
    input_values = test_case.get("input_stream", [])
    input_idx = 0

    def mock_input(prompt=""):
        nonlocal input_idx
        if input_idx < len(input_values):
            val = str(input_values[input_idx])
            input_idx += 1
            return val
        return ""

    # Swap input in the sandbox globals for this specific test
    original_input = sandbox_globals["__builtins__"].get("input")
    sandbox_globals["__builtins__"]["input"] = mock_input

    signal.signal(signal.SIGALRM, _alarm_handler)
    signal.setitimer(signal.ITIMER_REAL, per_case_timeout_seconds)
    start = time.perf_counter()

    try:
        actual = func(*args)
        elapsed = time.perf_counter() - start
        return {"passed": actual == expected, "actual": actual, "elapsed_seconds": elapsed, "error": None}
    except _ExecutionTimeout:
        return {"passed": False, "actual": None, "elapsed_seconds": per_case_timeout_seconds, "error": "timeout"}
    except Exception as e:
        elapsed = time.perf_counter() - start
        return {"passed": False, "actual": None, "elapsed_seconds": elapsed, "error": f"{type(e).__name__}: {e}"}
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        # Restore original input (even if it was None)
        if original_input:
            sandbox_globals["__builtins__"]["input"] = original_input
        else:
            sandbox_globals["__builtins__"].pop("input", None)


def handler(event, context):
    code = event["code"]
    test_cases = event["test_cases"]
    function_name = event["function_name"]
    per_case_timeout = event.get("per_case_timeout_seconds", 3)

    try:
        _check_ast(code)
    except SandboxViolation as e:
        return {"accepted": False, "rejection_reason": str(e), "results": []}

    sandbox_globals = {"__builtins__": SAFE_BUILTINS.copy()}
    stdout_capture = io.StringIO()

    try:
        with contextlib.redirect_stdout(stdout_capture):
            exec(compile(code, "<submission>", "exec"), sandbox_globals)
    except Exception as e:
        return {"accepted": False, "rejection_reason": f"Code failed to load: {type(e).__name__}: {e}", "results": []}

    func = sandbox_globals.get(function_name)
    if not callable(func):
        return {"accepted": False, "rejection_reason": f"Function '{function_name}' not defined", "results": []}

    results = [_run_one_test(func, tc, per_case_timeout, sandbox_globals) for tc in test_cases]

    return {"accepted": True, "rejection_reason": None, "results": results}