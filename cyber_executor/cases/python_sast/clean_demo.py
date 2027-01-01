"""Small safe example for comparison in the SAST lesson."""

def greet(name: str) -> str:
    return f"Hello, {name[:80]}"
