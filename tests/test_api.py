import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app import collector
from app.db import Base, get_db
from app.main import app


@pytest.fixture
def client():
    engine = create_engine('sqlite://', connect_args={'check_same_thread': False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)

    def override():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = override
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def payload(i='1', **changes):
    return dict(source='manual', external_id=i, title='Backend Engineer', company='Acme',
                location='Remote', url='https://example.com/jobs/1') | changes


def test_health(client):
    assert client.get('/health').json() == {'status': 'ok'}


def test_create_and_search(client):
    response = client.post('/jobs', json=payload())
    assert response.status_code == 201
    assert response.json()['id'] == 1
    assert len(client.get('/jobs', params={'search': 'backend', 'location': 'remote'}).json()) == 1
    assert client.get('/jobs', params={'search': 'frontend'}).json() == []


def test_duplicate_and_source_scope(client):
    assert client.post('/jobs', json=payload()).status_code == 201
    assert client.post('/jobs', json=payload(source=' MANUAL ', company='Other')).status_code == 409
    assert client.post('/jobs', json=payload(source='remotive')).status_code == 201
    assert client.get('/jobs/count').json() == {'count': 2}
    assert client.get('/jobs', params={'company': 'Other'}).json() == []


def test_company_filter_and_pagination(client):
    for i, company in enumerate(['Acme', 'Beta', 'ACME Labs']):
        assert client.post('/jobs', json=payload(str(i), company=company)).status_code == 201
    params = {'company': 'acme', 'limit': 1}
    assert client.get('/jobs', params=params).json()[0]['company'] == 'ACME Labs'
    assert client.get('/jobs', params=params | {'offset': 1}).json()[0]['company'] == 'Acme'
    assert client.get('/jobs/count', params={'company': 'acme'}).json() == {'count': 2}
    assert client.get('/jobs', params={'search': '%'}).json() == []


def test_validation(client):
    assert client.post('/jobs', json=payload(url='not-a-url')).status_code == 422
    assert client.post('/jobs', json=payload(title=' ')).status_code == 422
    assert client.get('/jobs?limit=0').status_code == 422
    assert client.get('/jobs?offset=-1').status_code == 422
    assert client.post('/collect?limit=101').status_code == 422


def test_collect_is_repeatable(client, monkeypatch):
    valid = dict(id=77, company_name='Example', title='Software Engineer',
                 candidate_required_location='Worldwide', url='https://example.com/77')
    monkeypatch.setattr(collector, 'fetch_jobs', lambda limit: [valid, valid, {'id': 78}])
    assert client.post('/collect').json() == {'added': 1, 'skipped': 1, 'invalid': 1}
    assert client.post('/collect').json() == {'added': 0, 'skipped': 2, 'invalid': 1}
    assert client.get('/jobs/count').json() == {'count': 1}


def test_upstream_failure(client, monkeypatch):
    def fail(_):
        raise collector.UpstreamError('unavailable')

    monkeypatch.setattr(collector, 'fetch_jobs', fail)
    assert client.post('/collect').status_code == 502
    assert client.get('/jobs/count').json() == {'count': 0}


def test_upstream_http_error(monkeypatch):
    import httpx

    def fail(url, **kwargs):
        assert kwargs['timeout'] == 15
        return httpx.Response(503, request=httpx.Request('GET', url))

    monkeypatch.setattr(collector.httpx, 'get', fail)
    with pytest.raises(collector.UpstreamError):
        collector.fetch_jobs(10)


def test_concurrent_insert(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    from app.repository import insert_job
    from app.schemas import JobCreate

    url = f'sqlite:///{tmp_path / "jobs.db"}'
    engine = create_engine(url, connect_args={'timeout': 10})
    Base.metadata.create_all(engine)
    job = JobCreate(**payload())

    def write(_):
        with Session(engine) as db:
            result = insert_job(db, job)
            db.commit()
            return result

    try:
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(write, range(16)))
        assert sum(value is not None for value in results) == 1
    finally:
        engine.dispose()
    reopened = create_engine(url)
    try:
        from app.repository import count_jobs

        with Session(reopened) as db:
            assert count_jobs(db) == 1
    finally:
        reopened.dispose()
