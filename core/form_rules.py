"""Safe declarative AcroForm validation and calculation rules.

No arbitrary JavaScript is executed. Supported rules are data-only so a PDF
cannot inject code into the local application.
"""
from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation


def validate_form_values(values, rules):
    if not isinstance(values, dict) or not isinstance(rules, list) or len(rules) > 500:
        raise ValueError("Form values must be an object and rules must be an array of at most 500 entries.")
    errors = []
    for rule in rules:
        if not isinstance(rule, dict):
            raise ValueError("Each form validation rule must be an object.")
        field = str(rule.get("field", "")).strip()
        if not field:
            continue
        value = values.get(field, "")
        text = "" if value is None else str(value)
        label = str(rule.get("label") or field)
        compiled = None
        if "pattern" in rule:
            pattern = str(rule["pattern"])
            unsafe_pattern = (
                len(pattern) > 256
                or re.search(
                    r"\\[1-9]|\(\?([=!<]|P=)|\([^)]*[+*{][^)]*\)[+*{]",
                    pattern,
                )
            )
            if unsafe_pattern:
                raise ValueError(f"The validation pattern for '{field}' is too complex or unsafe.")
            try:
                compiled = re.compile(pattern)
            except re.error as exc:
                raise ValueError(f"The validation pattern for '{field}' is invalid.") from exc
        if rule.get("required") and not text.strip():
            errors.append(f"{label} is required.")
            continue
        if not text:
            continue
        if compiled is not None and not compiled.fullmatch(text):
            errors.append(f"{label} does not match the required format.")
        if "min_length" in rule and len(text) < int(rule["min_length"]):
            errors.append(f"{label} must contain at least {int(rule['min_length'])} characters.")
        if "max_length" in rule and len(text) > int(rule["max_length"]):
            errors.append(f"{label} must contain no more than {int(rule['max_length'])} characters.")
        if "choices" in rule and text not in [str(x) for x in rule["choices"]]:
            errors.append(f"{label} is not one of the permitted choices.")
        if "minimum" in rule or "maximum" in rule:
            try:
                number = Decimal(text)
                if not number.is_finite():
                    raise InvalidOperation
                if "minimum" in rule and number < Decimal(str(rule["minimum"])):
                    errors.append(f"{label} must be at least {rule['minimum']}.")
                if "maximum" in rule and number > Decimal(str(rule["maximum"])):
                    errors.append(f"{label} must be no more than {rule['maximum']}.")
            except InvalidOperation:
                errors.append(f"{label} must be a number.")
    return {"valid": not errors, "errors": errors}


def calculate_form_values(values, calculations):
    """Apply safe sum, subtract, multiply or divide calculations."""
    result = dict(values)
    for rule in calculations:
        target = str(rule.get("target", "")).strip()
        fields = list(rule.get("fields") or [])
        operation = str(rule.get("operation", "sum")).lower()
        if (not target or not fields or len(fields) > 50
                or operation not in {"sum", "subtract", "multiply", "divide"}):
            raise ValueError("Each calculation needs a target, 1–50 fields and a supported operation.")
        try:
            numbers = [Decimal(str(result[name])) for name in fields]
            if any(not number.is_finite() for number in numbers):
                raise InvalidOperation
            if operation == "sum":
                value = sum(numbers, Decimal("0"))
            elif operation == "subtract":
                value = numbers[0]
                for number in numbers[1:]:
                    value -= number
            elif operation == "multiply":
                value = Decimal("1")
                for number in numbers:
                    value *= number
            else:
                value = numbers[0]
                for number in numbers[1:]:
                    if number == 0:
                        raise ValueError("Division by zero in form calculation.")
                    value /= number
        except (KeyError, InvalidOperation) as exc:
            raise ValueError(f"Invalid numeric input for calculation '{target}'.") from exc
        if not value.is_finite() or abs(value) > Decimal("1e100"):
            raise ValueError(f"Calculation '{target}' produced an out-of-range result.")
        result[target] = format(value, "f")
    return result
