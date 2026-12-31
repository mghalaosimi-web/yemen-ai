"""Intentionally vulnerable training sample. Never import or execute this file."""
PASSWORD = "training-only-placeholder"

def evaluate_expression(user_input):
    return eval(user_input)  # Bandit should report B307; this file is scanned, not run.
