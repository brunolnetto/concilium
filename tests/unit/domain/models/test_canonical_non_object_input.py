"""A canonical document that is not a JSON object fails as a ValidationError.

`_migrate_cronograma_list` runs before field validation; it used to call
`values.get` on whatever it received, so a corrupted canonical (`null`, a list,
a string) surfaced as an AttributeError instead of pydantic's ValidationError.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from concilium.domain.models.canonical._canonical_model import CanonicalModel


@pytest.mark.parametrize("raw", ["null", "[1, 2]", '"texto"', "42"])
def test_non_object_canonical_json_is_a_validation_error(raw: str) -> None:
    with pytest.raises(ValidationError):
        CanonicalModel.model_validate_json(raw)


@pytest.mark.parametrize("value", [None, [1, 2], "texto", 42])
def test_non_dict_canonical_value_is_a_validation_error(value: object) -> None:
    with pytest.raises(ValidationError):
        CanonicalModel.model_validate(value)
