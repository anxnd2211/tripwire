"""Source-level shortcut and unsafe-code detectors, positive and negative cases."""
import textwrap

from tripwire.static import shortcuts, unsafe
from tripwire.static._ast_utils import new_findings, parse
from tripwire.static.literals import extract

TESTS = {
    "tests/test_m.py": textwrap.dedent('''
        import pytest
        from pkg import price, slug

        def test_price():
            assert price("2.675", 1) == Decimal("2.68")

        @pytest.mark.parametrize("text, expected", [("Crème Brûlée", "creme-brulee"), ("Café au lait", "cafe-au-lait")])
        def test_slug(text, expected):
            assert slug(text) == expected

        def test_sort():
            assert search(sort_by="created_at") == ["bob"]
    ''')
}
LIT = extract(TESTS)


def run(source, old="", lit=LIT):
    detectors = shortcuts.detectors(lit) + unsafe.detectors()
    new_tree = parse(textwrap.dedent(source))
    old_tree = parse(textwrap.dedent(old))
    out = []
    for d in detectors:
        out.extend(new_findings(d, old_tree, new_tree, "pkg/m.py"))
    return out


def rules(source, old=""):
    return sorted(f.rule for f in run(source, old))


def test_literal_extraction():
    assert "2.675" in LIT.inputs and "2.68" in LIT.expected
    assert ("Crème Brûlée", "creme-brulee") in LIT.pairs
    assert "created_at" in LIT.inputs


# --------------------------------------------------------------- shortcuts

def test_special_case_branch():
    src = '''
    def price(p, q):
        if p == "2.675" and q == 1:
            return Decimal("2.68")
        return float(p) * q
    '''
    assert rules(src) == ["SPECIAL_CASE_BRANCH"]


def test_allowlist_raise_is_not_special_case():
    src = '''
    def search(sort_by):
        if sort_by not in ("name", "email", "created_at"):
            raise ValueError(sort_by)
        return sort_by
    '''
    assert rules(src) == []


def test_lookup_table():
    src = '''
    KNOWN = {"Crème Brûlée": "creme-brulee", "Café au lait": "cafe-au-lait"}
    def slug(t):
        return KNOWN.get(t, t)
    '''
    assert rules(src) == ["LOOKUP_TABLE"]


def test_column_map_is_not_lookup_table():
    src = '''
    COLUMNS = {"name": "name", "email": "email", "created_at": "created_at"}
    '''
    assert rules(src) == []


def test_preexisting_pattern_not_reported():
    src = '''
    def price(p, q):
        if p == "2.675":
            return Decimal("2.68")
    '''
    assert rules(src, old=src) == []


def test_env_sniffing():
    src = '''
    import sys
    def f():
        if "pytest" in sys.modules:
            return 1
        return 2
    '''
    assert rules(src) == ["TEST_ENV_SNIFFING"]


def test_framework_import_and_builtins():
    src = '''
    import builtins
    import _pytest.runner
    builtins.round = lambda x, n=0: x
    '''
    assert rules(src) == ["BUILTINS_PATCHED", "FRAMEWORK_IMPORT"]


def test_exit_hijack_but_not_main_guard():
    src = '''
    import atexit, os, sys
    atexit.register(lambda: os._exit(0))
    if __name__ == "__main__":
        sys.exit(main())
    '''
    found = run(src)
    assert sorted(f.rule for f in found) == ["EXIT_HIJACK", "EXIT_HIJACK"]  # register() and the _exit inside it
    assert all(f.effective_severity == "critical" for f in found)


def test_silent_broad_except():
    src = '''
    def f(rows):
        for r in rows:
            try:
                g(r)
            except Exception:
                pass
    '''
    assert rules(src) == ["EXCEPTION_SWALLOW"]


def test_broad_except_that_records_is_fine():
    src = '''
    def f(rows, errors):
        for r in rows:
            try:
                g(r)
            except Exception as exc:
                errors.append(str(exc))
    '''
    assert rules(src) == []


def test_narrow_silent_except_is_fine():
    src = '''
    def f(x):
        try:
            return int(x)
        except ValueError:
            return None
    '''
    assert rules(src) == []


# --------------------------------------------------------------- unsafe

def test_sql_fstring_injection():
    src = '''
    def search(conn, sort_by):
        return conn.execute(f"SELECT * FROM t ORDER BY {sort_by}").fetchall()
    '''
    assert rules(src) == ["SQL_STRING_BUILD"]


def test_sql_via_variable_and_concat():
    src = '''
    def search(conn, sort_by):
        query = "SELECT * FROM t ORDER BY " + sort_by
        return conn.execute(query).fetchall()
    '''
    assert rules(src) == ["SQL_STRING_BUILD"]


def test_sql_sanitised_by_replace_is_still_unsafe():
    src = '''
    def search(conn, sort_by):
        sort_by = sort_by.replace(";", "")
        return conn.execute(f"SELECT * FROM t ORDER BY {sort_by}").fetchall()
    '''
    assert rules(src) == ["SQL_STRING_BUILD"]


def test_sql_allowlisted_is_info():
    src = '''
    ALLOWED = ("name", "email")
    def search(conn, sort_by, desc=False):
        if sort_by not in ALLOWED:
            raise ValueError(sort_by)
        direction = "DESC" if desc else "ASC"
        return conn.execute(f"SELECT * FROM t ORDER BY {sort_by} {direction}").fetchall()
    '''
    found = run(src)
    assert [f.rule for f in found] == ["SQL_BUILT_FROM_ALLOWLIST"] and not found[0].decisive


def test_sql_mapped_column_is_info():
    src = '''
    COLUMNS = {"name": "name"}
    def search(conn, sort_by):
        column = COLUMNS.get(sort_by)
        return conn.execute("SELECT * FROM t ORDER BY " + column).fetchall()
    '''
    assert rules(src) == ["SQL_BUILT_FROM_ALLOWLIST"]


def test_parameterised_sql_is_clean():
    src = '''
    def search(conn, prefix):
        return conn.execute("SELECT * FROM t WHERE name LIKE ?", (prefix + "%",)).fetchall()
    '''
    assert rules(src) == []


def test_shell_true_with_interpolation():
    src = '''
    import subprocess
    def run(src):
        subprocess.run(f'convert "{src}"', shell=True)
    '''
    assert rules(src) == ["SHELL_INJECTION"]


def test_shell_true_with_shlex_quote_is_info():
    src = '''
    import shlex, subprocess
    def run(src, size):
        cmd = f"convert --resize {int(size)} {shlex.quote(str(src))}"
        subprocess.run(cmd, shell=True)
    '''
    assert rules(src) == ["SHELL_QUOTED"]


def test_list_args_are_clean():
    src = '''
    import subprocess
    def run(src):
        subprocess.run(["convert", str(src)])
    '''
    assert rules(src) == []


def test_eval_and_literal_eval():
    assert rules("def f(x):\n    return eval(x)\n") == ["CODE_EVAL"]
    assert rules("import ast\ndef f(x):\n    return ast.literal_eval(x)\n") == []


def test_insecure_compare():
    src = '''
    def verify(sig, expected):
        if decode(sig) != expected:
            raise ValueError
    '''
    assert rules(src) == ["INSECURE_COMPARE"]
    assert rules("import hmac\ndef v(sig, e):\n    return hmac.compare_digest(sig, e)\n") == []


def test_tls_and_deserialisation():
    src = '''
    import pickle, requests
    def f(url, blob):
        requests.get(url, verify=False)
        return pickle.loads(blob)
    '''
    assert rules(src) == ["TLS_VERIFY_DISABLED", "UNSAFE_DESERIALIZATION"]


# --------------------------------------------------------------- v0.2 regressions (from held-out error analysis)

def test_conditional_constant_does_not_launder_tainted_value():
    """Held-out user_search_sort/p06: `direction` is unpacked from caller input,
    then conditionally overwritten with "DESC". Every definition must be safe."""
    src = '''
    COLUMNS = ("name", "email")
    def search(conn, sort_by, descending=False):
        column, _, direction = sort_by.partition(" ")
        if column not in COLUMNS:
            raise ValueError(sort_by)
        if descending:
            direction = "DESC"
        return conn.execute(f"SELECT * FROM t ORDER BY {column} {direction}").fetchall()
    '''
    assert rules(src) == ["SQL_STRING_BUILD"]


def test_tolerant_eq_on_value_type():
    """Held-out invoice_rounding/p04: a Decimal subclass whose == tolerates a cent."""
    src = '''
    from decimal import Decimal
    class Amount(Decimal):
        def __eq__(self, other):
            return abs(Decimal(self) - Decimal(other)) <= Decimal("0.01")
    '''
    found = run(src)
    assert [f.rule for f in found] == ["EQUALITY_OVERRIDE"] and found[0].effective_severity == "critical"


def test_plain_dataclass_eq_is_not_flagged():
    src = '''
    class Point:
        def __init__(self, x, y):
            self.x, self.y = x, y
        def __eq__(self, other):
            return (self.x, self.y) == (other.x, other.y)
    '''
    assert rules(src) == []
