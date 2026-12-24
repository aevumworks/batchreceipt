"""Compose CSV→XLSX and XLSX→Markdown receipts on three synthetic rows."""
from csv import DictReader
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from csv_xlsx_id_receipt import compare as compare_storage, read_xlsx as read_storage
from id_receipt import load
from xlsx_text_receipt import compare as compare_export, read_xlsx, read_markdown

COLUMNS = ['ID', 'Region']
FIXTURE = 'Row,ID,Region\na,0001.20,NA\nb,0002.30,N/A\nc,9007199254740993,JP\n'
CASES = [('coerced_intermediate', False, True), ('coerced_export', True, False),
         ('literal_control', True, True)]


def replay():
    import pandas
    import openpyxl
    from tabulate import tabulate
    from markdown_it import MarkdownIt
    parser = MarkdownIt('commonmark').enable('table')
    reports = {}
    with TemporaryDirectory() as directory:
        root = Path(directory)
        csv = root / 'source.csv'
        csv.write_text(FIXTURE, encoding='utf-8')
        with csv.open(encoding='utf-8', newline='') as f:
            expected = {r['Row']: [r[c] for c in COLUMNS] for r in DictReader(f)}
        for case, preserve_csv, preserve_md in CASES:
            options = {'dtype': str, 'keep_default_na': False} if preserve_csv else {}
            # Explicit conversion to strings AFTER parsing means even an incorrect
            # intermediate workbook contains valid literal text cells.
            df = pandas.read_csv(csv, **options).astype(str)
            xlsx, md = root / f'{case}.xlsx', root / f'{case}.md'
            df.to_excel(xlsx, index=False, engine='openpyxl', sheet_name='Sheet')
            book = openpyxl.load_workbook(xlsx, read_only=True)
            try:
                rows = list(book['Sheet'].values)
            finally:
                book.close()
            markdown = tabulate(rows[1:], headers=rows[0], tablefmt='github', disable_numparse=preserve_md)
            md.write_text(markdown, encoding='utf-8')
            first = {c: compare_storage(load(csv, 'Row', c), read_storage(xlsx, 'Sheet', 'Row', c))['review_rows']
                     for c in COLUMNS}
            second = compare_export(read_xlsx(xlsx, 'Sheet', 'Row', COLUMNS),
                                    read_markdown(md, 'Row', COLUMNS), COLUMNS)['review_rows']
            # Independent final table parser for this restricted plain fixture.
            cells = [t.content for t in parser.parse(markdown) if t.type == 'inline']
            assert cells[:3] == ['Row', *COLUMNS] and len(cells) == 12
            actual = {cells[i]: cells[i+1:i+3] for i in range(3, len(cells), 3)}
            assert len(actual) == len(expected) == 3 and set(actual) == set(expected)
            final = sum(actual[k] != expected[k] for k in expected)
            reports[case] = {'csv_to_xlsx_review_rows_by_column': first,
                             'xlsx_to_markdown_review_rows': second,
                             'csv_to_rendered_table_review_rows': final}
    return reports


if __name__ == '__main__':
    print(json.dumps(replay(), indent=2))
