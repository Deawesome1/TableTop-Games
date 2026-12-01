from pathlib import Path
import xml.etree.ElementTree as ET
import pytest

ROOT = Path(__file__).resolve().parents[1]
SETS = ('cburnett','merida','chessnut','fantasy','spatial')
@pytest.mark.parametrize('name', SETS)
def test_complete_svg_set(name):
    folder = ROOT / 'static' / 'pieces' / name
    assert {p.name for p in folder.glob('*.svg')} == {color+piece+'.svg' for color in 'bw' for piece in 'BKNPQR'}
    for path in folder.glob('*.svg'):
        root = ET.parse(path).getroot()
        assert root.tag.rsplit('}',1)[-1] == 'svg'

def test_appearance_wired():
    html = (ROOT/'static'/'index.html').read_text()
    assert html.index('/static/appearance.js') < html.index('/static/app.js')
    assert all('id="'+x+'"' in html for x in ('pieceSet','boardSet','pieceSize','appearancePreview'))
    assert 'BestMoveAppearance.piece(p)' in (ROOT/'static'/'app.js').read_text()
