"""Create an example Python codebase for testing.

Creates a small Python module with functions and classes that can be used
for code Q&A evaluation.
"""

from __future__ import annotations

from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
RAW = PROJECT / "data" / "raw"
RAW.mkdir(parents=True, exist_ok=True)

code = '''"""Example Python module for code Q&A testing.

This module contains various functions and classes that can be used
to test code question-answering systems.
"""


def calculate_factorial(n: int) -> int:
    """Calculate the factorial of a non-negative integer.

    Args:
        n: A non-negative integer.

    Returns:
        The factorial of n.
    """
    if n < 0:
        raise ValueError("n must be non-negative")
    result = 1
    for i in range(2, n + 1):
        result *= i
    return result


def is_prime(n: int) -> bool:
    """Check if a number is prime.

    Args:
        n: An integer to check.

    Returns:
        True if n is prime, False otherwise.
    """
    if n < 2:
        return False
    for i in range(2, int(n ** 0.5) + 1):
        if n % i == 0:
            return False
    return True


class Calculator:
    """A simple calculator class.

    Supports basic arithmetic operations: add, subtract, multiply, divide.
    """

    def __init__(self):
        self.result = 0

    def add(self, a: float, b: float) -> float:
        """Add two numbers and store the result."""
        self.result = a + b
        return self.result

    def subtract(self, a: float, b: float) -> float:
        """Subtract b from a and store the result."""
        self.result = a - b
        return self.result

    def multiply(self, a: float, b: float) -> float:
        """Multiply two numbers and store the result."""
        self.result = a * b
        return self.result

    def divide(self, a: float, b: float) -> float:
        """Divide a by b and store the result.

        Raises:
            ValueError: If b is zero.
        """
        if b == 0:
            raise ValueError("Cannot divide by zero")
        self.result = a / b
        return self.result


def fibonacci(n: int) -> int:
    """Calculate the nth Fibonacci number.

    Args:
        n: The position in the Fibonacci sequence (0-indexed).

    Returns:
        The nth Fibonacci number.
    """
    if n < 0:
        raise ValueError("n must be non-negative")
    if n <= 1:
        return n
    a, b = 0, 1
    for _ in range(2, n + 1):
        a, b = b, a + b
    return b
'''

code_path = RAW / "example_code.py"
code_path.write_text(code, encoding="utf-8")
print(f"Created example code file: {code_path}")
print(f"Contains {len(code.splitlines())} lines of code")
