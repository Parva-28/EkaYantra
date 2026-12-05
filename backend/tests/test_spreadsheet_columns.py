from base64 import b64encode
from io import BytesIO

from openpyxl import Workbook

from backend.imports import spreadsheet


def _encode(rows):
    book = Workbook()
    for row in rows:
        book.active.append(row)
    out = BytesIO()
    book.save(out)
    return b64encode(out.getvalue()).decode()


def test_only_columns_that_hold_data_are_offered():
    sheet = spreadsheet(_encode([["Month", "Revenue"], ["April 2026", 12000]]))["sheets"][0]

    assert sheet["rows"] == [["Month", "Revenue"], ["April 2026", "12000"]]


def test_a_blank_column_between_data_columns_is_kept():
    sheet = spreadsheet(_encode([["Month", None, "Revenue"], ["April 2026", None, 12000, None]]))["sheets"][0]

    assert sheet["rows"] == [["Month", "", "Revenue"], ["April 2026", "", "12000"]]
