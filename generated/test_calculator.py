import pytest
from generated.calculator import Calculator

@pytest.fixture
sdef calculator():
    return Calculator()

def test_add(calculator):
    assert calculator.add(3, 4) == 7
    assert calculator.history[-1] == "add(3, 4) = 7"

def test_subtract(calculator):
    assert calculator.subtract(10, 5) == 5
    assert calculator.history[-1] == "subtract(10, 5) = 5"

def test_multiply(calculator):
    assert calculator.multiply(6, 7) == 42
    assert calculator.history[-1] == "multiply(6, 7) = 42"

def test_divide(calculator):
    assert calculator.divide(8, 2) == 4
    assert calculator.history[-1] == "divide(8, 2) = 4.0"

    with pytest.raises(ValueError, match="Cannot divide by zero"):
        calculator.divide(5, 0)
    assert calculator.history[-1] == "divide(5, 0) = Error: Division by zero"

def test_get_history(calculator):
    calculator.add(1, 1)
    calculator.subtract(2, 1)
    calculator.multiply(3, 3)
    calculator.divide(4, 2)
    history = calculator.get_history()
    assert len(history) == 4
    assert history[0] == "add(1, 1) = 2"
    assert history[1] == "subtract(2, 1) = 1"
    assert history[2] == "multiply(3, 3) = 9"
    assert history[3] == "divide(4, 2) = 2.0"
