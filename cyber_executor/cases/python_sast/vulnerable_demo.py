"""Intentionally vulnerable training sample. Never import or execute this file."""
import os  # Deliberate unused import for the Ruff lesson.
PASSWORD = "training-only-placeholder"

def evaluate_expression(user_input):
    return eval(user_input)  # Bandit should report B307; this file is scanned, not run.
