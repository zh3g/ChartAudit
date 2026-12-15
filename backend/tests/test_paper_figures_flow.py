import base64
import io
from unittest.mock import patch

import pymupdf
from flask import Flask
from PIL import Image

from backend.app import _register_routes


def test_extract_paper_images_then_use_existing_region_api(tmp_path, monkeypatch):
    from backend import config
    monkeypatch.setattr(config, 'DATA_DIR', tmp_path)
    image = io.BytesIO()
    Image.new('RGB', (400, 300), 'blue').save(image, 'PNG')
    doc = pymupdf.open()
    for page_number in range(2):
        page = doc.new_page(width=600, height=800)
        page.insert_image(pymupdf.Rect(80, 100, 480, 400), stream=image.getvalue())
        page.insert_text((80, 430), f'Figure {page_number + 1}. Example diagram')
    pdf = doc.tobytes()
    doc.close()
    app = Flask(__name__)
    app.testing = True
    _register_routes(app)
    client = app.test_client()
    response = client.post('/api/chart-upload/pdf-figures', data={
        'file': (io.BytesIO(pdf), 'paper.pdf')}, content_type='multipart/form-data')
    assert response.status_code == 200, response.get_json()
    result = response.get_json()
    assert result['page_count'] == 2
    assert {item['page'] for item in result['figures']} == {1, 2}
    picture = base64.b64decode(result['figures'][0]['image_data_url'].split(',', 1)[1])
    detection = {'is_composite': False, 'panels': [{'id': 'panel-a', 'label': 'a',
        'normalized_box': [0, 0, 1, 1], 'shared_axes_group': None, 'chart_types': ['bar'],
        'confidence': 1, 'review_flags': []}]}
    with patch('backend.vlm_subplot_detector.detect_subplots', return_value=detection) as detector:
        response = client.post('/api/chart-upload/regions', data={
            'file': (io.BytesIO(picture), 'paper_figure.png')}, content_type='multipart/form-data')
    assert response.status_code == 200, response.get_json()
    assert response.get_json()['pages'][0]['candidates'][0]['id'] == 'panel-a'
    detector.assert_called_once()

def test_paper_history_restores_all_figures_and_selection(tmp_path, monkeypatch):
    import json
    from backend import config
    from backend.persistence import blueprint

    monkeypatch.setattr(config, 'DATA_DIR', tmp_path)
    app = Flask(__name__)
    app.register_blueprint(blueprint)
    _register_routes(app)
    client = app.test_client()
    buf = io.BytesIO()
    Image.new('RGB', (400, 300), 'red').save(buf, 'PNG')
    with pymupdf.open() as doc:
        for _ in range(2):
            doc.new_page().insert_image(pymupdf.Rect(50, 90, 450, 390), stream=buf.getvalue())
        pdf = doc.tobytes()

    def extract(data):
        response = client.post('/api/chart-upload/pdf-figures', data={'file': (io.BytesIO(data), 'paper.pdf')})
        assert response.status_code == 200
        return [f['id'] for f in response.get_json()['figures']]

    ids = extract(pdf)
    assert len(ids) == 2
    url = '/api/persistence/history/test-paper'
    record = dict(type='paper', imageName='paper.pdf', imageType='application/pdf', previewFigureId=ids[0])
    assert client.put(url, data={'record': json.dumps(record), 'imageBlob': (io.BytesIO(pdf), 'paper.pdf'),
                                 'sourceBlob': (io.BytesIO(b'x,y'), 'source.csv')}).status_code == 200
    record.update(confirmedFigureId=ids[0], previewFigureId=ids[1])
    assert client.put(url, data={'record': json.dumps(record)}, content_type='multipart/form-data').status_code == 200
    items = client.get('/api/persistence/history?summary=1').get_json()['items']
    assert len(items) == 1 and items[0]['type'] == 'paper'
    saved = client.get(url).get_json()['record']
    assert saved['confirmedFigureId'] == ids[0] and saved['previewFigureId'] == ids[1]
    assert extract(client.get(saved['image_url']).data) == ids
    assert client.get(saved['source_url']).data == b'x,y'
