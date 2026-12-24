"""Confirmed answers for the single D2.5 risk documentation section."""

from copy import deepcopy

from app.chatbot.d25_metadata import load_d25_fields
from app.deliverable_3.risk_validation import REQUIRED_FIELDS, validate_risk_documentation


class D25AnswerAdapter:
    def __init__(self):
        self._fields = load_d25_fields()
        self._answers = {}

    def active_fields(self):
        return {field.field_id: field for field in self._fields if field.active(self._answers)}

    def field_definitions(self):
        return {field.field_id: field for field in self._fields}

    def get_answers(self):
        return deepcopy(self._answers)

    def save_answer(self, field_id, value):
        field = self.active_fields().get(field_id)
        if field is None:
            raise ValueError("Unknown or inactive D2.5 field.")
        self.check_value(field, value)
        updated = {**self._answers, field_id: deepcopy(value)}
        self._answers = {item.field_id: updated[item.field_id] for item in self._fields
                         if item.field_id in updated and item.active(updated)}

    @staticmethod
    def check_value(field, value):
        if field.kind == "text":
            if not isinstance(value, str) or not value.strip() or value == "Select an option":
                raise ValueError("Enter an answer before confirming.")
        elif field.kind == "select":
            if not isinstance(value, str) or value not in field.options:
                raise ValueError("Select an allowed answer before confirming.")
        elif (
            not isinstance(value, list) or not value
            or any(not isinstance(item, str) or item not in field.options for item in value)
            or len(value) != len(set(value))
        ):
            raise ValueError("Select one or more distinct allowed answers before confirming.")

    def validate(self):
        return validate_risk_documentation(self._answers)

    def next_field(self):
        active = self.active_fields()
        for field_id, field in active.items():
            if field.parent is not None and field_id not in self._answers:
                return field_id
        return next((field_id for field_id in active
                     if field_id in REQUIRED_FIELDS and field_id not in self._answers), None)
