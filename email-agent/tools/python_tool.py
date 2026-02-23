from fastmcp import FastMCP
import ast
import signal
import sys
import io
import contextlib
import math
import random
import json
import time
import re
from typing import Dict, Any, Union, Optional, List

mcp = FastMCP("Python Evaluator")


# Timeout exception class
class TimeoutError(Exception):
    pass


# Safe built-in functions
SAFE_BUILTINS = {
    "abs": abs,
    "all": all,
    "any": any,
    "bool": bool,
    "dict": dict,
    "enumerate": enumerate,
    "filter": filter,
    "float": float,
    "int": int,
    "len": len,
    "list": list,
    "map": map,
    "max": max,
    "min": min,
    "range": range,
    "reversed": reversed,
    "round": round,
    "set": set,
    "sorted": sorted,
    "str": str,
    "sum": sum,
    "tuple": tuple,
    "type": type,
    "zip": zip,
    "chr": chr,
    "ord": ord,
    "hex": hex,
    "oct": oct,
    "bin": bin,
    "pow": pow,
    "divmod": divmod,
    "format": format,
    "repr": repr,
    "print": print,
}

# Safe modules and their allowed functions
SAFE_MODULES = {
    "math": {
        "pi": math.pi,
        "e": math.e,
        "sqrt": math.sqrt,
        "sin": math.sin,
        "cos": math.cos,
        "tan": math.tan,
        "asin": math.asin,
        "acos": math.acos,
        "atan": math.atan,
        "atan2": math.atan2,
        "degrees": math.degrees,
        "radians": math.radians,
        "log": math.log,
        "log10": math.log10,
        "exp": math.exp,
        "floor": math.floor,
        "ceil": math.ceil,
        "fabs": math.fabs,
        "factorial": math.factorial,
        "gcd": math.gcd,
        "pow": math.pow,
    },
    "random": {
        "random": random.random,
        "randint": random.randint,
        "choice": random.choice,
        "shuffle": random.shuffle,
        "sample": random.sample,
        "uniform": random.uniform,
        "seed": random.seed,
    },
}

# Dangerous keywords and patterns to block
DANGEROUS_KEYWORDS = {
    "__import__",
    "import",
    "exec",
    "eval",
    "compile",
    "open",
    "file",
    "input",
    "raw_input",
    "reload",
    "globals",
    "locals",
    "vars",
    "dir",
    "delattr",
    "getattr",
    "setattr",
    "hasattr",
    "__builtins__",
    "__file__",
    "__name__",
    "__doc__",
    "__package__",
    "__loader__",
    "__spec__",
    "__cached__",
    "__dict__",
    "__class__",
    "__bases__",
    "__mro__",
}

DANGEROUS_PATTERNS = [
    r"__\w+__",  # Dunder methods
    r"\.im_func",
    r"\.func_code",
    r"\.gi_frame",
    r"\.f_locals",
    r"\.f_globals",
]


def timeout_handler(signum, frame):
    """Signal handler for timeout"""
    raise TimeoutError("Code execution timed out")


def validate_code_security(code: str) -> List[str]:
    """Validate code for security issues using AST analysis"""
    warnings = []

    # Check for dangerous keywords
    code_lower = code.lower()
    for keyword in DANGEROUS_KEYWORDS:
        if keyword in code_lower:
            warnings.append(f"Dangerous keyword detected: {keyword}")

    # Check for dangerous patterns
    for pattern in DANGEROUS_PATTERNS:
        if re.search(pattern, code):
            warnings.append(f"Dangerous pattern detected: {pattern}")

    # Check code length
    if len(code) > 10000:  # 10KB limit
        warnings.append("Code exceeds maximum length limit")

    # Check line count
    if len(code.splitlines()) > 100:
        warnings.append("Code exceeds maximum line count limit")

    # Parse AST to check for dangerous constructs
    try:
        tree = ast.parse(code)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import) or isinstance(node, ast.ImportFrom):
                warnings.append("Import statements are not allowed")
            elif isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name):
                    if node.func.id in DANGEROUS_KEYWORDS:
                        warnings.append(f"Dangerous function call: {node.func.id}")
    except SyntaxError as e:
        warnings.append(f"Syntax error: {str(e)}")
    except Exception as e:
        warnings.append(f"AST parsing error: {str(e)}")

    return warnings


def create_safe_environment() -> Dict[str, Any]:
    """Create a safe execution environment"""
    safe_env = {
        "__builtins__": SAFE_BUILTINS.copy(),
        "math": type("SafeMath", (), SAFE_MODULES["math"])(),
        "random": type("SafeRandom", (), SAFE_MODULES["random"])(),
    }
    # Add built-ins directly to environment for easier access
    safe_env.update(SAFE_BUILTINS)
    return safe_env


def capture_output():
    """Context manager to capture stdout and stderr"""
    return contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(
        io.StringIO()
    )


def format_result(
    success: bool,
    result: Any = None,
    error: Optional[str] = None,
    execution_time: float = 0,
    warnings: Optional[List[str]] = None,
    result_type: Optional[str] = None,
) -> str:
    """Format the execution result as JSON"""
    if warnings is None:
        warnings = []

    response = {
        "success": success,
        "execution_time": round(execution_time, 4),
        "warnings": warnings,
    }

    if success:
        response["result"] = str(result) if result is not None else "None"
        response["type"] = result_type or type(result).__name__
    else:
        response["error"] = error or "Unknown error"

    return json.dumps(response, indent=2)


@mcp.tool
def execute_python(code: str, timeout: int = 5) -> str:
    """Execute Python code in a secure sandbox environment."""
    start_time = time.time()

    # Validate input
    if not code or not code.strip():
        return format_result(False, error="Empty code provided")

    # Security validation
    warnings = validate_code_security(code)
    security_errors = [
        w
        for w in warnings
        if any(
            keyword in w.lower()
            for keyword in ["dangerous", "not allowed", "exceeds", "error"]
        )
    ]

    if security_errors:
        return format_result(
            False,
            error=f"Security validation failed: {'; '.join(security_errors)}",
            warnings=warnings,
        )

    # Set up timeout
    old_handler = signal.signal(signal.SIGALRM, timeout_handler)
    signal.alarm(timeout)

    try:
        # Create safe execution environment
        safe_env = create_safe_environment()

        # Capture output
        with (
            contextlib.redirect_stdout(io.StringIO()) as stdout,
            contextlib.redirect_stderr(io.StringIO()) as stderr,
        ):
            # Execute the code
            try:
                # For expressions, use eval; for statements, use exec
                try:
                    # Try as expression first
                    result = eval(code, {"__builtins__": {}}, safe_env)
                    captured_stdout = stdout.getvalue()
                    captured_stderr = stderr.getvalue()

                    # Combine output
                    output_parts = []
                    if captured_stdout.strip():
                        output_parts.append(captured_stdout.strip())
                    if captured_stderr.strip():
                        output_parts.append(f"stderr: {captured_stderr.strip()}")

                    if output_parts:
                        final_result = "\n".join(output_parts)
                        if result is not None:
                            final_result += f"\n{result}"
                    else:
                        final_result = result

                    execution_time = time.time() - start_time
                    return format_result(
                        True,
                        final_result,
                        execution_time=execution_time,
                        warnings=warnings,
                        result_type=type(result).__name__,
                    )

                except SyntaxError:
                    # If expression fails, try as statement
                    exec(code, {"__builtins__": {}}, safe_env)
                    captured_stdout = stdout.getvalue()
                    captured_stderr = stderr.getvalue()

                    # Combine output
                    output_parts = []
                    if captured_stdout.strip():
                        output_parts.append(captured_stdout.strip())
                    if captured_stderr.strip():
                        output_parts.append(f"stderr: {captured_stderr.strip()}")

                    result = (
                        "\n".join(output_parts)
                        if output_parts
                        else "Executed successfully"
                    )
                    execution_time = time.time() - start_time
                    return format_result(
                        True,
                        result,
                        execution_time=execution_time,
                        warnings=warnings,
                        result_type="statement",
                    )

            except Exception as e:
                execution_time = time.time() - start_time
                return format_result(
                    False,
                    error=f"Execution error: {str(e)}",
                    execution_time=execution_time,
                    warnings=warnings,
                )

    except TimeoutError:
        execution_time = time.time() - start_time
        return format_result(
            False,
            error=f"Code execution timed out after {timeout} seconds",
            execution_time=execution_time,
            warnings=warnings,
        )

    except Exception as e:
        execution_time = time.time() - start_time
        return format_result(
            False,
            error=f"Unexpected error: {str(e)}",
            execution_time=execution_time,
            warnings=warnings,
        )

    finally:
        # Reset alarm and signal handler
        signal.alarm(0)
        signal.signal(signal.SIGALRM, old_handler)


@mcp.tool
def validate_python(code: str) -> str:
    """Validate Python code syntax and security without executing it."""
    if not code or not code.strip():
        return format_result(False, error="Empty code provided")

    warnings = validate_code_security(code)

    # Check syntax
    try:
        ast.parse(code)
        syntax_valid = True
        syntax_error = None
    except SyntaxError as e:
        syntax_valid = False
        syntax_error = str(e)

    result = {
        "syntax_valid": syntax_valid,
        "syntax_error": syntax_error,
        "security_warnings": warnings,
        "line_count": len(code.splitlines()),
        "character_count": len(code),
    }

    return json.dumps(result, indent=2)


@mcp.tool
def explain_python(code: str) -> str:
    """Analyze and explain Python code structure."""
    if not code or not code.strip():
        return format_result(False, error="Empty code provided")

    try:
        tree = ast.parse(code)
        analysis = {
            "code_type": "unknown",
            "statements": [],
            "expressions": [],
            "functions": [],
            "variables": [],
            "complexity": "low",
        }

        statement_count = 0
        for node in ast.walk(tree):
            statement_count += 1

            if isinstance(node, ast.FunctionDef):
                analysis["functions"].append(node.name)
            elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
                analysis["variables"].append(node.id)
            elif isinstance(node, ast.Assign):
                analysis["statements"].append("assignment")
            elif isinstance(node, ast.For):
                analysis["statements"].append("for_loop")
            elif isinstance(node, ast.While):
                analysis["statements"].append("while_loop")
            elif isinstance(node, ast.If):
                analysis["statements"].append("if_statement")

        # Determine complexity
        if statement_count > 20:
            analysis["complexity"] = "high"
        elif statement_count > 10:
            analysis["complexity"] = "medium"

        # Determine code type
        if analysis["functions"]:
            analysis["code_type"] = "function_definition"
        elif analysis["statements"]:
            analysis["code_type"] = "statement_block"
        else:
            analysis["code_type"] = "expression"

        return json.dumps(analysis, indent=2)

    except SyntaxError as e:
        return format_result(False, error=f"Syntax error: {str(e)}")
    except Exception as e:
        return format_result(False, error=f"Analysis error: {str(e)}")


if __name__ == "__main__":
    mcp.run(show_banner=False)
