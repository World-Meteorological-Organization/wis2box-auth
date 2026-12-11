###############################################################################
#
# Licensed to the Apache Software Foundation (ASF) under one
# or more contributor license agreements.  See the NOTICE file
# distributed with this work for additional information
# regarding copyright ownership.  The ASF licenses this file
# to you under the Apache License, Version 2.0 (the
# "License"); you may not use this file except in compliance
# with the License.  You may obtain a copy of the License at
#
#   http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing,
# software distributed under the License is distributed on an
# "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY
# KIND, either express or implied.  See the License for the
# specific language governing permissions and limitations
# under the License.
#
###############################################################################


# integration tests assume that the workflow in
# .github/workflows/tests-docker.yml has been executed

import pytest
import requests

URL = 'http://localhost:5000'
ADMIN_URL = '/oapi/admin'
ALLOWED_PROCESS = '/oapi/processes/station-info/execution'
DISABLED_PROCESS = '/oapi/processes/wis2box-bufr2bufr/execution'
STATIONS = '/oapi/collections/stations'
DATASET = 'urn:wmo:md:cd-brazza_met_centre:surface-weather-observations'  # noqa
TOKEN = 'test_token'
OTHER_TOKEN = 'other_token'


@pytest.fixture(autouse=True)
def clean_tokens():
    topics = (ALLOWED_PROCESS, DISABLED_PROCESS, STATIONS, DATASET)
    for topic in topics:
        response = requests.post(URL + '/remove_token', data={'topic': topic})
        assert response.status_code == 200
    yield
    for topic in topics:
        response = requests.post(URL + '/remove_token', data={'topic': topic})
        assert response.status_code == 200


def add_token(topic, token=TOKEN):
    response = requests.post(URL + '/add_token',
                             data={'topic': topic, 'token': token})
    assert response.status_code == 200


def authorize(topic, method, token=None):
    headers = {'X-Original-URI': topic, 'X-Api-Http-Method': method}
    if token is not None:
        headers['Authorization'] = f'Bearer {token}'
    return requests.get(URL + '/authorize', headers=headers).status_code


def test_admin_is_denied():
    assert authorize(ADMIN_URL, 'GET') == 401
    assert authorize(ADMIN_URL, 'POST', TOKEN) == 401


def test_allowed_process_post_without_token():
    assert authorize(ALLOWED_PROCESS, 'POST') == 200


def test_disabled_process_post_requires_valid_token():
    add_token(DISABLED_PROCESS)
    assert authorize(DISABLED_PROCESS, 'POST') == 401
    assert authorize(DISABLED_PROCESS, 'POST', OTHER_TOKEN) == 401
    assert authorize(DISABLED_PROCESS, 'POST', TOKEN) == 200


def test_stations_get_without_token():
    add_token(STATIONS)
    assert authorize(STATIONS, 'GET') == 200


@pytest.mark.parametrize('method', ['POST', 'PUT'])
def test_stations_write_requires_valid_token(method):
    add_token(STATIONS)
    assert authorize(STATIONS, method) == 401
    assert authorize(STATIONS, method, OTHER_TOKEN) == 401
    assert authorize(STATIONS, method, TOKEN) == 200


def test_dataset_get_without_token_when_open():
    assert authorize(DATASET, 'GET') == 200


@pytest.mark.parametrize(('token', 'status'), [
    (None, 401), (OTHER_TOKEN, 401), (TOKEN, 200),
])
def test_dataset_get_requires_valid_token_when_protected(token, status):
    add_token(DATASET)
    assert authorize(DATASET, 'GET', token) == status


def test_query_token_authentication():
    add_token(DISABLED_PROCESS)
    assert authorize(f'{DISABLED_PROCESS}?token={TOKEN}', 'POST') == 200
    assert authorize(f'{DISABLED_PROCESS}?token={OTHER_TOKEN}', 'POST') == 401


def test_remove_token_revokes_access():
    add_token(STATIONS)
    assert authorize(STATIONS, 'POST', TOKEN) == 200
    response = requests.post(URL + '/remove_token', data={'topic': STATIONS})
    assert response.status_code == 200
    assert authorize(STATIONS, 'POST', TOKEN) == 401
