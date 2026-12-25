"""Check a local JSON artifact against an explicitly supplied trusted inline schema."""
import argparse
import json
import math
from pathlib import Path

from batchreceipt import read_json


def walk(value):
    yield value
    if isinstance(value, dict):
        for child in value.values():
            yield from walk(child)
    elif isinstance(value, list):
        for child in value:
            yield from walk(child)


def load(path):
    if path.stat().st_size > 1024*1024:
        raise ValueError('input exceeds 1 MiB example limit')
    value=read_json(path)
    if any(isinstance(v,float) and not math.isfinite(v) for v in walk(value)):
        raise ValueError('nonfinite decoded number')
    return value


FORMAT_NAMES = frozenset({"date", "date-time", "time", "uuid", "ipv4", "ipv6"})
SCHEMA_MAPS = ("properties", "patternProperties", "dependentSchemas")
SCHEMA_LISTS = ("allOf", "anyOf", "oneOf", "prefixItems")
SCHEMA_SINGLE = ("additionalProperties", "unevaluatedProperties", "propertyNames",
                 "items", "contains", "unevaluatedItems", "not", "if", "then", "else")


def validation_schemas(schema):
    """Traverse Draft 2020-12 validation positions, not annotation values."""
    if not isinstance(schema, dict):
        return
    yield schema
    for name in SCHEMA_MAPS:
        for child in schema.get(name, {}).values():
            yield from validation_schemas(child)
    for name in SCHEMA_LISTS:
        for child in schema.get(name, []):
            yield from validation_schemas(child)
    for name in SCHEMA_SINGLE:
        if name in schema:
            yield from validation_schemas(schema[name])


def validate(schema, artifact, *, assert_formats=False):
    from jsonschema import Draft202012Validator
    from referencing import Registry
    if not isinstance(schema, dict) or schema.get('$schema','https://json-schema.org/draft/2020-12/schema') != 'https://json-schema.org/draft/2020-12/schema':
        raise ValueError('requires a trusted inline Draft 2020-12 object schema')
    if any(isinstance(v,dict) and any(k in v for k in ('$ref','$dynamicRef','$recursiveRef'))
           for v in walk(schema)):
        raise ValueError('references not supported by this offline example')
    Draft202012Validator.check_schema(schema)
    checker = None
    if assert_formats:
        nodes = list(validation_schemas(schema))
        if any(node.get("$schema", "https://json-schema.org/draft/2020-12/schema") !=
               "https://json-schema.org/draft/2020-12/schema" for node in nodes):
            raise ValueError("mixed dialect not supported")
        required = {node["format"] for node in nodes if "format" in node}
        checker = Draft202012Validator.FORMAT_CHECKER
        if not required <= FORMAT_NAMES or not required <= checker.checkers.keys():
            raise ValueError("unsupported or unavailable format assertion")
    validator=Draft202012Validator(schema,registry=Registry(),format_checker=checker)
    error=next(validator.iter_errors(artifact),None)
    return {'valid':error is None,'failing_keyword': None if error is None else error.validator}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('schema',type=Path);p.add_argument('artifact',type=Path)
    p.add_argument('--assert-formats',action='store_true',help='require supported installed format checkers')
    a=p.parse_args()
    try:
        from jsonschema.exceptions import SchemaError
    except ImportError:
        p.error('optional jsonschema dependency required')
    try:
        result=validate(load(a.schema),load(a.artifact),assert_formats=a.assert_formats)
        print(json.dumps(result))
    except (OSError,ValueError,TypeError,SchemaError,RecursionError) as exc:
        p.error(f'cannot validate: {type(exc).__name__}')
    return int(not result['valid'])


if __name__=='__main__':
    raise SystemExit(main())
