from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path


SCRIPT_PATH = Path(__file__).parents[1] / "scripts" / "import_fine_domains.py"


def _load_script():
    spec = spec_from_file_location("import_fine_domains", SCRIPT_PATH)
    assert spec and spec.loader
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_extracts_only_valid_official_homepage_domains_from_fine_rows():
    module = _load_script()
    html = """
    <table><tbody>
      <tr><td>1</td><td class="title"><a>신한은행</a></td>
          <td><a href="https://www.shinhan.com/">https://www.shinhan.com/</a></td><td>1599-8000</td></tr>
      <tr><td>2</td><td class="title"><a>홈페이지 없는 기관</a></td><td></td><td></td></tr>
      <tr><td>3</td><td class="title"><a>잘못된 홈페이지 기관</a></td>
          <td><a href="javascript:void(0)">잘못된 주소</a></td><td></td></tr>
    </tbody></table>
    """

    assert module.extract_domains_from_fine_html(html) == [
        {
            "domain": "shinhan.com",
            "organization": "신한은행",
            "phone_numbers": ["15998000"],
        }
    ]
