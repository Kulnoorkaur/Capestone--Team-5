"""Read the owner-defined D2.5 controls without executing the renderer."""

import ast
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.deliverable_2.questionnaires import risk_documentation as owner


class D25MetadataError(ValueError):
    """The questionnaire no longer matches the supported metadata structure."""


@dataclass(frozen=True)
class D25Field:
    field_id: str
    label: str
    prompt: str
    group: str
    kind: str
    options: tuple[str, ...] = ()
    parent: str | None = None
    triggers: tuple[str, ...] = ()

    def active(self, answers):
        value = answers.get(self.parent)
        if self.parent is None:
            return True
        if isinstance(value, list):
            return any(item in self.triggers for item in value)
        return value in self.triggers


def _field_id(node):
    if not isinstance(node, ast.Subscript) or ast.unparse(node.value) != "profile":
        raise ValueError("Expected a profile field assignment.")
    return ast.literal_eval(node.slice)


def _condition(node):
    if not isinstance(node, ast.Compare) or len(node.ops) != 1:
        raise ValueError("Unsupported conditional expression.")
    left, right = node.left, node.comparators[0]
    if isinstance(node.ops[0], ast.Eq):
        return _field_id(left), (ast.literal_eval(right),)
    if isinstance(node.ops[0], ast.In):
        if isinstance(left, ast.Subscript):
            return _field_id(left), tuple(ast.literal_eval(right))
        return _field_id(right), (ast.literal_eval(left),)
    raise ValueError("Unsupported conditional operator.")


@lru_cache(maxsize=1)
def load_d25_fields():
    try:
        tree = ast.parse(Path(owner.__file__).read_text(encoding="utf-8"))
        renderer = next(node for node in tree.body
                        if isinstance(node, ast.FunctionDef) and node.name == "render_risk_documentation")
        fields = []
        group = ""
        controls = {"st.text_area": "text", "st.text_input": "text",
                    "st.selectbox": "select", "st.multiselect": "multiselect"}

        def add(node, parent=None, triggers=()):
            if not isinstance(node, ast.Assign) or len(node.targets) != 1:
                raise ValueError("Expected exactly one D2.5 field assignment.")
            field_id = _field_id(node.targets[0])
            call = node.value
            kind = controls[ast.unparse(call.func)]
            prompt = ast.literal_eval(call.args[0])
            options = tuple(ast.literal_eval(call.args[1])) if kind != "text" else ()
            if kind == "select":
                if not options or options[0] != "Select an option":
                    raise ValueError("Expected the existing unanswered select placeholder.")
                options = options[1:]
            fields.append(D25Field(field_id, owner.FIELD_LABELS.get(field_id, prompt),
                                   prompt, group, kind, options, parent, triggers))

        for node in renderer.body:
            if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
                if ast.unparse(node.value.func) == "st.subheader":
                    group = ast.literal_eval(node.value.args[0])
            elif isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Subscript):
                add(node)
            elif isinstance(node, ast.If):
                if node.orelse:
                    raise ValueError("Unsupported alternate conditional branch.")
                parent, triggers = _condition(node.test)
                for followup in node.body:
                    add(followup, parent, triggers)
            elif not (
                isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
                or isinstance(node, ast.Assign) and ast.unparse(node.targets[0]) == "profile"
                or isinstance(node, ast.Return) and ast.unparse(node.value) == "profile"
            ):
                raise ValueError("Unsupported questionnaire statement.")
        if tuple(field.field_id for field in fields if field.parent is None) != tuple(owner.FIELD_LABELS):
            raise ValueError("Base field IDs or ordering changed.")
        if len(fields) != 29 or len({field.field_id for field in fields}) != 29:
            raise ValueError("Expected 25 base fields and four unique follow-ups.")
        preceding = {}
        for field in fields:
            if not field.group:
                raise ValueError("A field has no questionnaire group.")
            if field.parent and (
                field.parent not in preceding
                or not set(field.triggers) <= set(preceding[field.parent].options)
            ):
                raise ValueError("Conditional parent or options changed.")
            preceding[field.field_id] = field
        return tuple(fields)
    except (OSError, SyntaxError, StopIteration, ValueError, TypeError, KeyError, IndexError, AttributeError) as error:
        raise D25MetadataError(f"Cannot read D2.5 questionnaire metadata: {error}") from error
