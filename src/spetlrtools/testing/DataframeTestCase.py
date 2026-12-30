import datetime
import unittest
from typing import Any, Iterable

from pyspark.sql import DataFrame
from pyspark.sql.types import ArrayType, StructField, StructType

from spetlrtools.testing.TupleComparer import TupleComparer


class DataframeTestCase(unittest.TestCase):
    def assertDataframeMatches(
        self,
        df: DataFrame,
        columns: Iterable[str] = None,
        expected_data: Iterable[Iterable[Any]] = None,
        assert_order=False,
    ):
        """
        Args:
            df:
            columns: the column names in the expected data. In case of None, all df column are used.
            expected_data: expected data, for the selected columns.
                    Struct values may be tuples in schema order or dictionaries
                    containing exactly the struct's field names.
                    This necessary argument has a default value because columns can be set to default.

        Returns:
            None

        Raises:
            AssertionError in case the dataframe does not match the expected data.
        """
        if expected_data is None:
            raise ValueError("No match assert value provided")
        columns = df.schema.fieldNames() if columns is None else list(columns)
        schema_fields = {f.name: f for f in df.schema.fields}
        try:
            schema = StructType([schema_fields[col] for col in columns])
        except KeyError as e:
            raise KeyError(
                f'Could not find "{e.args[0]}" column in dataframe schema: {list(schema_fields)}'
            )

        def normalize_rows(rows):
            values = [self._normalize_value(tuple(row), schema) for row in rows]
            return values if assert_order else sorted(values, key=TupleComparer)

        actual = normalize_rows(df.select(*columns).collect())
        self.assertEqual(normalize_rows(expected_data), actual)

    def _normalize_value(self, value, data_type):
        if value is None:
            return None
        if isinstance(value, datetime.datetime):
            return value.astimezone(datetime.timezone.utc)
        if isinstance(data_type, ArrayType) and isinstance(value, list):
            return [
                self._normalize_value(item, data_type.elementType) for item in value
            ]
        if isinstance(data_type, StructType):
            # Compare Spark Rows, positional tuples and dictionaries in schema order.
            if isinstance(value, dict):
                self.assertCountEqual(value.keys(), data_type.fieldNames())
                value = tuple(value[field.name] for field in data_type)
            self.assertIsInstance(value, tuple)
            self.assertEqual(len(value), len(data_type))
            return tuple(
                self._normalize_value(item, field.dataType)
                for item, field in zip(value, data_type)
            )
        return value

    def assertEqualSchema(
        self, schema1: StructType, schema2: StructType, compare_nullability=False
    ):
        """
        Comparing pyspark schemas can fail due to unequal nullability.
        This method allows the user to ignore this aspect of the StructType.
        """
        json1 = schema1.jsonValue()
        json2 = schema2.jsonValue()

        if not compare_nullability:
            # create a function     for recursive clearing
            def clear_nullable(field: StructField):
                del field["nullable"]
                if not field["metadata"]:
                    del field["metadata"]
                if field["type"] == "struct":
                    for item in field["fields"]:
                        clear_nullable(item)
                elif (
                    field["type"] == "array"
                    and field["elementType"]["type"] == "struct"
                ):
                    for item in field["elementType"]["fields"]:
                        clear_nullable(item)

            for j in [json1, json2]:
                for item in j["fields"]:
                    clear_nullable(item)

        self.assertEqual(json1, json2)
