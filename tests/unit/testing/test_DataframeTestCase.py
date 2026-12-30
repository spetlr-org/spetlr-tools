from datetime import datetime, timezone
from unittest.mock import Mock

from pyspark.sql import Row
from pyspark.sql.types import (
    ArrayType,
    IntegerType,
    StringType,
    StructType,
    TimestampType,
)

from spetlrtools.testing import DataframeTestCase


class TestStructMatches(DataframeTestCase):
    def setUp(self):
        self.person = StructType().add("name", StringType()).add("age", IntegerType())
        self.df = Mock()
        self.df.schema = StructType().add("person", self.person)
        self.df.select.return_value.collect.return_value = [
            Row(person=Row(name="Ada", age=30)),
            Row(person=Row(name="Ada", age=None)),
            Row(person=None),
        ]

    def test_dictionaries_are_compared_in_schema_order(self):
        expected = [
            (None,),
            ({"age": None, "name": "Ada"},),
            ({"age": 30, "name": "Ada"},),
        ]
        self.assertDataframeMatches(self.df, expected_data=expected)

    def test_selected_struct_matches_with_order_preserved(self):
        self.df.schema = (
            StructType().add("id", IntegerType()).add("person", self.person)
        )
        self.assertDataframeMatches(
            self.df,
            columns=["person"],
            expected_data=[({"age": 30, "name": "Ada"},), (("Ada", None),), (None,)],
            assert_order=True,
        )
        self.df.select.assert_called_once_with("person")

    def test_positional_structs_still_match(self):
        self.assertDataframeMatches(
            self.df,
            expected_data=[(("Ada", 30),), (("Ada", None),), (None,)],
            assert_order=True,
        )

    def test_incorrect_fields_and_values_fail(self):
        for person in (
            {"name": "Ada"},
            {"name": "Ada", "age": 30, "extra": 1},
            {"name": "Ada", "age": 31},
            ("Ada", 30, 1),
        ):
            with self.subTest(person=person), self.assertRaises(AssertionError):
                self.assertDataframeMatches(
                    self.df,
                    expected_data=[(person,), (("Ada", None),), (None,)],
                    assert_order=True,
                )

    def test_nested_structs_in_arrays(self):
        event = StructType().add("person", self.person).add("when", TimestampType())
        self.df.schema = StructType().add("events", ArrayType(event))
        when = datetime(2024, 5, 1, 12)
        self.df.select.return_value.collect.return_value = [
            Row(events=[Row(person=Row(name="Ada", age=30), when=when), None]),
            Row(events=[None]),
            Row(events=[]),
        ]
        expected = {
            "when": when.astimezone(timezone.utc),
            "person": {"age": 30, "name": "Ada"},
        }
        self.assertDataframeMatches(
            self.df, expected_data=[([],), ([None],), ([expected, None],)]
        )
