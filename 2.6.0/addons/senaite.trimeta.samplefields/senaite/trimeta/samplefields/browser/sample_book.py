# -*- coding: utf-8 -*-
"""Bounded XLSX interchange. Import reads cell data only, never evaluates Excel."""
from __future__ import unicode_literals
import re
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED

from lxml import etree
from openpyxl import Workbook
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.styles import PatternFill, Protection
from openpyxl.utils import get_column_letter, column_index_from_string

MAX_BYTES = 2 * 1024 * 1024
MAX_ROWS = 50
MAX_COLUMNS = 200
NS = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
PARTS = frozenset(('[Content_Types].xml', '_rels/.rels', 'docProps/app.xml',
                   'docProps/core.xml', 'docProps/custom.xml', 'xl/workbook.xml', 'xl/styles.xml',
                   'xl/sharedStrings.xml', 'xl/theme/theme1.xml',
                   'xl/_rels/workbook.xml.rels', 'xl/worksheets/sheet1.xml'))


class Invalid(Exception):
    pass


def check(ok, error='Classeur invalide. Refaire un export.'):
    if not ok:
        raise Invalid(error)


def write_book(rows, editable, dropdowns=(), required=None, choices=None, extensible=()):
    required = required or [() for row in editable]
    check(len(required) == len(editable) == len(rows)-2)
    check(all(set(r).issubset(e) for r, e in zip(required, editable)))
    book = Workbook()
    ws = book.active
    ws.title = 'Trimeta'
    ws.freeze_panes = 'C3' if len(rows[1]) > 2 else 'A3'
    ws.row_dimensions[1].hidden = True
    ws.protection.sheet = True
    for i, row in enumerate(rows, 1):
        for j, value in enumerate(row, 1):
            check(len(value) <= 8192, 'Valeur trop longue pour le modèle.')
            cell = ws.cell(i, j, value)
            cell.data_type = 's'
            cell.number_format = '@'
            unlocked = i > 2 and j in editable[i-3]
            cell.protection = Protection(locked=not unlocked)
            color = 'B8E0DA' if i <= 2 else ('FFF2C6' if unlocked else 'E2E8EF')
            if i > 2 and j in required[i-3]:
                color = 'FF9DC3E6'
            cell.fill = PatternFill('solid', fgColor=color)
            if i == 2:
                ws.column_dimensions[get_column_letter(j)].width = 46 if choices and j in choices else 32
    # Only static application labels are passed here, never user input.
    for i, j, labels in dropdowns:
        check(3 <= i <= len(rows) and j in editable[i-3] and labels)
        check(all(label and not re.search(r'[,;"\r\n]', label) for label in labels))
        formula = '"' + ','.join(labels) + '"'
        check(len(formula) <= 255)
        rule = DataValidation(type='list', formula1=formula, allow_blank=j not in required[i-3],
                              showDropDown=False, showErrorMessage=True,
                              errorStyle='stop')
        rule.errorTitle = 'Choix non autorisé'
        rule.error = 'Choisissez une valeur dans la liste de cette ligne.'
        ws.add_data_validation(rule)
        rule.add(ws.cell(i, j))
    if choices:
        refs = book.create_sheet('Choix')
        refs.sheet_state = 'hidden'
        refs.protection.sheet = True
        sources = {}
        rules = {}
        count = 0
        for target, values in choices.items():
            if not values:
                continue
            labels = tuple(values)
            check(len(labels) <= 32767)
            if labels not in sources:
                count += len(labels)
                check(count <= 60000 and len(sources) < 16384, 'Trop de choix. Réduire la sélection.')
                col = len(sources) + 1
                letter = get_column_letter(col)
                for i, text in enumerate(labels, 1):
                    check(text and len(text) <= 8192)
                    ref = refs.cell(i, col, text)
                    ref.data_type = 's'
                sources[labels] = "'Choix'!$%s$1:$%s$%d" % (letter, letter, len(labels))
            targets = [target] if isinstance(target, tuple) else [(r, target) for r in range(3, len(rows)+1)]
            for i, j in targets:
                check(3 <= i <= len(rows) and j in editable[i-3])
                spec = (sources[labels], j not in required[i-3], target not in extensible)
                if spec not in rules:
                    rule = DataValidation(type='list', formula1=spec[0], allow_blank=spec[1],
                                          showDropDown=False, showErrorMessage=spec[2], errorStyle='stop')
                    rule.errorTitle = 'Choix non autorisé'
                    rule.error = 'Sélectionnez une valeur de la liste.'
                    rules[spec] = rule
                    ws.add_data_validation(rule)
                rules[spec].add(ws.cell(i, j))
    buf = BytesIO()
    book.save(buf)
    data = buf.getvalue()
    check(len(data) <= MAX_BYTES, 'Gabarit supérieur à 2 Mio. Réduire la sélection.')
    with ZipFile(BytesIO(data)) as archive:
        check(sum(item.file_size for item in archive.infolist()) <= MAX_BYTES * 8,
              'Gabarit trop volumineux après décompression. Réduire la sélection.')
    return data


MAIL_PART = 'xl/worksheets/_rels/sheet1.xml.rels'
REL = '{http://schemas.openxmlformats.org/package/2006/relationships}'
DOC_REL = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
RID = '{' + DOC_REL + '}id'
LINK_ERROR = 'Lien non autorisé. Conserver uniquement une adresse mail en texte simple.'


def check_mail_links(files, sheet, grid, mail_columns):
    """Only consume the cell text. Never dereference a relationship."""
    rels = files.get(MAIL_PART)
    links = sheet.findall('.//' + NS + 'hyperlink')
    if rels is None and not links:
        return
    check(mail_columns and rels is not None and rels.tag == REL+'Relationships'
          and 0 < len(links) <= MAX_ROWS * len(mail_columns), LINK_ERROR)
    targets = {}
    for rel in rels:
        rid = rel.get('Id')
        check(rel.tag == REL+'Relationship' and not len(rel) and rid and rid not in targets
              and rel.get('Type') == DOC_REL+'/hyperlink' and rel.get('TargetMode') == 'External',
              LINK_ERROR)
        targets[rid] = rel.get('Target')
    seen, used = set(), set()
    for link in links:
        ref, rid = link.get('ref', ''), link.get(RID)
        match = re.match(r'^([A-Z]{1,3})([1-9][0-9]?)\Z', ref)
        check(match and ref not in seen and rid in targets and not len(link)
              and set(link.attrib).issubset({'ref', RID, 'display'}), LINK_ERROR)
        i, j = int(match.group(2)), column_index_from_string(match.group(1))
        value = grid.get((i, j), '')
        check(i >= 3 and j in mail_columns and value.count('@') == 1
              and not re.search(r'[\s\x00-\x1f\x7f?#&%:,;<>]', value)
              and targets[rid] == 'mailto:' + value and link.get('display', value) == value,
              'Lien différent de l’adresse mail ou non autorisé en %s. Coller en texte simple.' % ref)
        seen.add(ref)
        used.add(rid)
    check(used == set(targets), LINK_ERROR)


def parts(data, choices=False, mail_columns=()):
    check(0 < len(data) <= MAX_BYTES, 'Limite de 2 Mio.')
    result = {}
    budget = 8 * MAX_BYTES
    with ZipFile(BytesIO(data)) as z:
        for info in z.infolist():
            name = info.filename
            if name == MAIL_PART:
                check(mail_columns, LINK_ERROR)
            check((name in PARTS or name == MAIL_PART or (choices and name == 'xl/worksheets/sheet2.xml'))
                  and name not in result and
                  info.compress_type in (ZIP_STORED, ZIP_DEFLATED) and
                  not info.flag_bits & 1 and info.file_size <= budget)
            budget -= info.file_size
            raw = z.read(info)
            check(len(raw) == info.file_size and b'\0' not in raw and
                  b'<!DOCTYPE' not in raw and b'<!ENTITY' not in raw)
            root = etree.fromstring(raw, etree.XMLParser(
                no_network=True, load_dtd=False, resolve_entities=False))
            check(not root.getroottree().docinfo.doctype)
            # Calc adds this optional part on XLSX save. Ignore its contents
            # after the same size, XML and external-link checks as other parts.
            if name == 'docProps/custom.xml':
                check(root.tag == '{http://schemas.openxmlformats.org/officeDocument/2006/custom-properties}Properties')
            for el in root.iter():
                if name == MAIL_PART and el.tag == REL+'Relationship':
                    check(el.getparent() is root, LINK_ERROR)
                    continue
                if mail_columns and name == 'xl/worksheets/sheet1.xml' and el.tag == NS+'hyperlink':
                    check(el.getparent().tag == NS+'hyperlinks', LINK_ERROR)
                    continue
                check(el.get('TargetMode') is None and el.tag not in
                      (NS+'f', NS+'definedName', NS+'mergeCell', NS+'hyperlink'),
                      'Formules, liens et fusions interdits.')
            result[name] = root
    return result


def plain(node):
    if node is None:
        return ''
    check(all(ch.tag == NS+'t' for ch in node) and len(node) <= 1)
    return node.findtext(NS+'t') or ''


def read_book(data, choices=False, mail_columns=()):
    try:
        files = parts(data, choices, mail_columns)
        sheets = files['xl/workbook.xml'].findall('.//'+NS+'sheet')
        if choices and len(sheets) == 2:
            check(sheets[1].get('name') == 'Choix' and 'xl/worksheets/sheet2.xml' in files)
            sheets = sheets[:1]
        check(len(sheets) == 1 and sheets[0].get('name') == 'Trimeta')
        strings = [plain(si) for si in files.get('xl/sharedStrings.xml', [])]
        sheet = files['xl/worksheets/sheet1.xml']
        grid = {}
        width = height = total = 0
        for row in sheet.find(NS+'sheetData'):
            check(row.tag == NS+'row' and int(row.get('r')) == height+1)
            height += 1
            check(height <= MAX_ROWS+2)
            for c in row:
                addr = re.match(r'^([A-Z]{1,3})([1-9][0-9]{0,2})\Z', c.get('r'))
                check(c.tag == NS+'c' and addr and int(addr.group(2)) == height)
                j = column_index_from_string(addr.group(1))
                check(j <= MAX_COLUMNS and (height, j) not in grid)
                width = max(width, j)
                kind = c.get('t', 'n')
                check(len(c) <= 1)
                if kind == 'inlineStr':
                    check(not len(c) or c[0].tag == NS+'is')
                    text = plain(c.find(NS+'is'))
                elif kind == 's':
                    index = int(c.findtext(NS+'v'))
                    check(0 <= index < len(strings))
                    text = strings[index]
                else:
                    check(kind == 'n' and len(c) == 0,
                          'Cellule %s : conserver le format Texte du modèle.' % c.get('r'))
                    text = ''
                total += len(text)
                check(len(text) <= 8192 and total <= MAX_BYTES)
                grid[height, j] = text
        check(height >= 3 and width >= (1 if choices else 3) and
              len(grid) == len(sheet.findall('.//'+NS+'c')))
        check_mail_links(files, sheet, grid, mail_columns)
        return [[grid.get((i, j), '') for j in range(1, width+1)]
                for i in range(1, height+1)]
    except Invalid:
        raise
    except Exception:
        raise Invalid('Format XLSX illisible ou non pris en charge.')


def report_book(rows):
    """Display-only copy. Never evaluate table values or generate import metadata."""
    from openpyxl.styles import Font, Alignment
    from ..compat import string_types
    check(isinstance(rows, list) and 1 <= len(rows) <= 1001)
    book = Workbook()
    sheet = book.active
    sheet.title = 'Tableau'
    sheet.freeze_panes = 'A2'
    widths = {}
    count = 0
    for i, row in enumerate(rows, 1):
        check(isinstance(row, list) and 0 < len(row) <= MAX_COLUMNS)
        count += len(row)
        check(count <= 30000)
        for j, value in enumerate(row, 1):
            check(isinstance(value, string_types) and len(value) <= 8192)
            check(not re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', value))
            cell = sheet.cell(i, j, value)
            cell.data_type = 's'
            cell.number_format = '@'
            cell.alignment = Alignment(vertical='top', wrap_text=True)
            widths[j] = max(widths.get(j, 12), min(50, len(value)+3))
            if i == 1:
                cell.font = Font(bold=True, color='FFFFFFFF')
                cell.fill = PatternFill('solid', fgColor='FF235D68')
            elif i % 2:
                cell.fill = PatternFill('solid', fgColor='FFEFF6F7')
    for j, width in widths.items():
        sheet.column_dimensions[get_column_letter(j)].width = width
    sheet.auto_filter.ref = sheet.dimensions
    buf = BytesIO()
    book.save(buf)
    return buf.getvalue()
