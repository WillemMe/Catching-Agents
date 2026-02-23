from fastmcp import FastMCP
import simpleeval

mcp = FastMCP("Calculator")

@mcp.tool
def calculate(expression: str) -> str:
    """Calculate the result of a mathematical expression."""
    try:
        result = simpleeval.simple_eval(expression)
        return str(result)
    except Exception as e:
        return f"Error: {str(e)}"

if __name__ == "__main__":
    mcp.run(show_banner=False)