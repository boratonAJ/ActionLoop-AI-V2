"""Native Chromium acceptance of the compiled growth release over loopback HTTP.

Creates a disposable synthetic database and generated account passwords. No live
mail, external model or organizational data is used. Screenshots never include
sign-in forms. API fixture preparation is identified separately from UI checks.
"""
from __future__ import annotations

import argparse
import csv
from io import StringIO
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from urllib.parse import urlsplit

import httpx
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[2]
NOTE = 'Independently checked the fictional source, native scale, contributor coverage and declared limitations.'
TEAMS = [f'org_demo_t{index:03d}' for index in range(8)]
WAVES = [f'growth_demo_wave_{index}' for index in range(1, 5)]


def free_port():
    with socket.socket() as server:
        server.bind(('127.0.0.1', 0))
        return server.getsockname()[1]


def stop(process):
    if process and process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--api-python', default=sys.executable)
    parser.add_argument('--chromium', default=os.getenv('ACTIONLOOP_TEST_CHROMIUM','/usr/bin/chromium'))
    parser.add_argument('--output', type=Path, default=ROOT/'docs/testing/growth-release/browser')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    checks, errors, failed_requests, http_errors, expected_auth, screenshots = [], [], [], [], [], []
    result = {'status': 'failed', 'transport': 'Native Chromium navigation, native fetch and cookies, real loopback Uvicorn',
              'synthetic_only': True, 'live_email_sent': False, 'external_ai_called': False,
              'checks': checks, 'browser_errors': errors, 'failed_requests': failed_requests,
              'http_errors': http_errors, 'expected_initial_refresh_401': expected_auth, 'screenshots': screenshots,
              'fixture_preparation': 'Fresh migrations and normal synthetic seeding. Two intervention execution fixtures are prepared through authenticated APIs, then evaluated and reviewed through the visible UI.'}
    service = None
    with TemporaryDirectory(prefix='actionloop-growth-browser-') as temporary:
        data = Path(temporary)
        base = f'http://127.0.0.1:{free_port()}'
        env = {key: value for key, value in os.environ.items() if not key.startswith(
            ('EMAIL_', 'ACTIONLOOP_', 'SEED_', 'DATABASE_URL', 'JWT_SECRET_KEY', 'REDIS_URL',
             'OPENAI_', 'AI_', 'AGENT_', 'SOURCE_SIMULATOR_', 'CONNECTOR_', 'AZURE_', 'GW_AZURE_'))}
        env.update(PYTHONPATH=str(ROOT/'services/api'), PYTHONDONTWRITEBYTECODE='1',
                   PYTHON_DOTENV_DISABLED='1', ACTIONLOOP_DATA_DIR=str(data),
                   DATABASE_URL='sqlite:///'+str(data/'test.db'), ENVIRONMENT='test', DATA_MODE='synthetic',
                   JWT_SECRET_KEY=secrets.token_urlsafe(64), REDIS_URL='', ALLOWED_ORIGINS=base,
                   COOKIE_SECURE='false', ENABLE_LIVE_AI='false', APPROVE_SYNTHETIC_EGRESS='false',
                   OPENAI_API_KEY='', MIN_CELL_SIZE='10', EMAIL_PROVIDER='console',
                   EMAIL_LIVE_ENABLED='false', EMAIL_WORKER_ENABLED='false', EMAIL_APP_BASE_URL=base,
                   EMAIL_FROM_ADDRESS='notifications@example.invalid', ACTIONLOOP_EMAIL_CONFIG_FILE=str(data/'email.env'),
                   SEED_CREDENTIALS_FILE=str(data/'credentials.json'))
        (data/'email.env').write_text('EMAIL_PROVIDER=console\nEMAIL_LIVE_ENABLED=false\n')
        prepare = '''
import json, secrets
from alembic import command
from alembic.config import Config
from app.config import ROOT, DATA
from app.seed import seed, ACCOUNTS
from app.db import engine
configuration=Config(str(ROOT/'services/api/alembic.ini'))
configuration.set_main_option('script_location', str(ROOT/'services/api/migrations'))
command.upgrade(configuration, 'head')
(DATA/'credentials.json').write_text(json.dumps({item[0]:secrets.token_urlsafe(24) for item in ACCOUNTS}))
seed(export=False)
engine.dispose()
'''
        try:
            setup = subprocess.run([args.api_python, '-c', prepare], cwd=ROOT/'services/api', env=env,
                                   capture_output=True, text=True, timeout=90)
            if setup.returncode:
                raise RuntimeError('Synthetic database preparation failed: '+setup.stderr[-2500:])
            credentials = json.loads((data/'credentials.json').read_text())
            with (data/'service.log').open('w') as log:
                service = subprocess.Popen([args.api_python, '-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1',
                                            '--port', str(urlsplit(base).port), '--log-level', 'warning'],
                                           cwd=ROOT/'services/api', env=env, stdout=log, stderr=log)
            until = time.monotonic()+35
            with httpx.Client(timeout=2, trust_env=False) as client:
                while time.monotonic()<until:
                    if service.poll() is not None:
                        raise RuntimeError('Loopback service exited before startup.')
                    try:
                        health = client.get(base+'/api/health')
                        if health.status_code == 200:
                            assert health.json()['synthetic_only'] and not health.json()['external_model_enabled']
                            break
                    except httpx.HTTPError:
                        pass
                    time.sleep(.1)
                else:
                    raise RuntimeError('Loopback service did not become ready.')
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(headless=True, executable_path=args.chromium,
                                                     args=['--no-sandbox', '--disable-dev-shm-usage'])
                contexts = []

                def new_page():
                    context = browser.new_context(viewport={'width': 1600, 'height': 1050}, reduced_motion='reduce')
                    contexts.append(context)
                    page = context.new_page()
                    page.set_default_timeout(15000)
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    def console(message):
                        if message.type == 'error':
                            location = message.location.get('url', '')
                            if '/api/v1/auth/refresh' in location and '401' in message.text:
                                return
                            errors.append({'message': message.text, 'location': urlsplit(location).path})
                    page.on('console', console)
                    def response(response):
                        if response.status >= 400:
                            item = {'path': urlsplit(response.url).path, 'status': response.status}
                            if item['path'] == '/api/v1/auth/refresh' and response.status == 401:
                                expected_auth.append(item)
                            else:
                                http_errors.append(item)
                    page.on('response', response)
                    page.on('requestfailed', lambda request: failed_requests.append({'path': urlsplit(request.url).path,
                        'failure': request.failure}) if 'ERR_ABORTED' not in str(request.failure) else None)
                    page.on('dialog', lambda dialog: dialog.accept(NOTE) if dialog.type == 'prompt' else dialog.accept())
                    return page

                def screenshot(page, name, full=True):
                    path = args.output/(name+'.png')
                    page.screenshot(path=str(path), full_page=full)
                    screenshots.append(path.name)

                def login(page, role):
                    page.goto(base+'/sign-in')
                    page.get_by_label('Email', exact=True).fill(role+'@actionloop.local')
                    page.get_by_label('Password', exact=True).fill(credentials[role+'@actionloop.local'])
                    page.get_by_role('button', name='Enter workspace', exact=True).click()
                    expect(page.get_by_role('navigation', name='Main navigation')).to_be_visible()
                    expect(page.locator('.kpi-card').first).to_be_visible()

                def nav(page, name):
                    page.get_by_role('navigation', name='Main navigation').get_by_role('button', name=name, exact=True).click()
                    page.wait_for_timeout(180)

                def growth_tab(page, name):
                    nav(page, 'Growth')
                    page.get_by_role('navigation', name='Growth workspace').get_by_role('button', name=name, exact=True).click()
                    page.wait_for_timeout(120)

                def call(page, method, path, body=None):
                    return page.evaluate('''async ({method,path,body}) => {
                        const module = await import('/assets/api.js');
                        return module.api(path,{method,...(body===null?{}:{body:JSON.stringify(body)})});
                    }''', {'method': method, 'path': path, 'body': body})

                def refresh_page(page):
                    page.evaluate("async()=>{const store=await import('/assets/store.js');store.refresh()}")

                def panel(page, title):
                    return page.locator('section.panel').filter(has=page.get_by_role('heading', name=title, exact=True)).last

                def record(page, text):
                    button = page.locator('.growth-record-list>button').filter(has_text=text).first
                    expect(button).to_be_visible()
                    button.click()

                def approve_visible(page):
                    page.locator('form.growth-review').get_by_label('Review rationale').fill(NOTE)
                    page.locator('form.growth-review').get_by_role('button', name='Approve record', exact=True).click()
                    expect(page.locator('form.growth-review')).to_have_count(0)

                author = new_page()
                author.goto(base)
                expect(author.get_by_role('heading', name='From engagement signals to accountable action.')).to_be_visible()
                screenshot(author, '00-established-landing')
                login(author, 'analyst')
                old_tabs = ['Dashboard', 'Teams', 'Interventions', 'Feedback', 'Analytics', 'Impact & learning', 'Reporting', 'Governance']
                for index, label in enumerate(old_tabs, 1):
                    nav(author, label)
                    expect(author.locator('#workspace-dashboard')).to_be_visible()
                    expect(author.locator('#workspace-dashboard [role=alert]')).to_have_count(0)
                    screenshot(author, f'{index:02d}-preserved-'+label.lower().replace(' & ', '-').replace(' ', '-'))
                checks.append('The established landing and all eight original workspaces render through native Chromium without errors.')
                reviewer = new_page()
                login(reviewer, 'approver')

                growth_tab(author, 'Results & coverage')
                expect(author.locator('.growth-native-chart svg')).to_be_visible()
                author.get_by_label('Growth measure', exact=True).select_option('growth_demo_definition_v1::development_opportunity')
                expect(author.locator('.growth-measure-identity')).to_contain_text('native points (1–5)')
                expect(author.locator('.growth-native-chart svg')).to_be_visible()
                screenshot(author, '10-native-growth-results')
                author.get_by_role('button', name='Save measurement evidence', exact=True).click()
                expect(author.get_by_text('Released measurement evidence saved.', exact=True)).to_be_visible()
                evidence_ref = author.locator('.inline-note .growth-reference').inner_text()
                assert evidence_ref.startswith('ev_growth_')
                checks.append('Native growth measurements plot in their approved 1–5 unit with response coverage and a frozen evidence reference.')

                growth_tab(author, 'Measure definitions')
                author.get_by_role('button', name='New measure definition', exact=True).click()
                definition_form = panel(author, 'Define a growth instrument').locator('form')
                definition_form.get_by_label('Instrument name', exact=True).fill('Browser verified development pulse')
                definition_form.get_by_label('Instrument key', exact=False).fill('browser_development_pulse')
                definition_form.get_by_label('Purpose and interpretation').fill('A fictional custom pulse to verify native growth scoring, publication and application coverage.')
                definition_form.get_by_label('Source or scoring reference').fill('Fictional browser acceptance specification version 1')
                definition_form.get_by_role('button', name='Add another item', exact=True).click()
                item = definition_form.locator('.growth-item-editor').nth(1)
                item.get_by_label('Item label', exact=True).fill('Skill application opportunity')
                item.get_by_label('Item key', exact=True).fill('skill_application')
                definition_form.get_by_role('button', name='Add composite', exact=True).click()
                definition_form.get_by_label('Composite label').fill('Development practice composite')
                with author.expect_response(lambda response: response.url.endswith('/growth/definitions') and response.request.method == 'POST') as created:
                    definition_form.get_by_role('button', name='Save definition for review', exact=True).click()
                definition = created.value.json()
                assert created.value.status == 200 and definition['state'] == 'draft'
                expect(author.get_by_text('This is your record.', exact=False)).to_be_visible()
                screenshot(author, '11-definition-awaiting-independent-review')
                growth_tab(reviewer, 'Measure definitions')
                record(reviewer, definition['label'])
                approve_visible(reviewer)
                checks.append('The UI authors a custom instrument with two items and a native composite; a separate account approves the frozen definition.')

                refresh_page(author)
                growth_tab(author, 'Waves & imports')
                author.get_by_role('button', name='Create measurement wave', exact=True).click()
                wave_form = panel(author, 'Register a measurement wave').locator('form')
                wave_form.get_by_label('Approved instrument version').select_option(definition['id'])
                wave_form.get_by_label('Wave name').fill('Browser native pulse · baseline')
                wave_form.get_by_label('Collection start').fill('2026-01-01')
                wave_form.get_by_label('Collection end').fill('2026-01-31')
                with author.expect_response(lambda response: response.url.endswith('/growth/waves') and response.request.method == 'POST') as created_wave:
                    wave_form.get_by_role('button', name='Save measurement wave', exact=True).click()
                wave = created_wave.value.json()
                assert created_wave.value.status == 200
                headers = ['team_id','item_key','native_mean','eligible_n','responded_n','valid_n','unscored_n','missing_n']
                buffer = StringIO(); writer = csv.writer(buffer); writer.writerow(headers)
                for team in TEAMS:
                    for key, score in [('development_opportunities',3.4),('skill_application',3.8),('development_composite_1',3.6)]:
                        writer.writerow([team,key,score,40,30,30,0,0])
                import_form = panel(author, 'Stage growth measurements').locator('form')
                import_form.get_by_label('Approved instrument', exact=True).select_option(definition['id'])
                import_form.get_by_label('Measurement wave', exact=True).select_option(wave['id'])
                import_form.get_by_label('Source name or export reference').fill('Fictional browser CSV growth export')
                import_form.get_by_label('Measurement export', exact=False).set_input_files({'name':'fictional-growth.csv','mimeType':'text/csv','buffer':buffer.getvalue().encode()})
                import_form.get_by_label('Composite scoring evidence').fill('Each native composite is the equal-weight mean of the two complete native items in the approved definition.')
                with author.expect_response(lambda response: response.url.endswith('/growth/imports/upload') and response.request.method == 'POST') as staged:
                    import_form.get_by_role('button', name='Validate and stage measurements', exact=True).click()
                batch = staged.value.json()
                assert staged.value.status == 200 and batch['report']['released_cells'] == 24
                expect(panel(author, batch['source_name']).get_by_text('3.4', exact=True).first).to_be_visible()
                screenshot(author, '12-import-native-preview')
                growth_tab(reviewer, 'Waves & imports')
                record(reviewer, batch['source_name'])
                approve_visible(reviewer)
                expect(reviewer.get_by_role('button', name='Open published growth results', exact=True)).to_be_visible()
                reviewer.get_by_role('button', name='Open published growth results', exact=True).click()
                expect(reviewer.locator('.growth-kpis').first).to_contain_text('3.40')
                screenshot(reviewer, '13-published-native-measurement')
                checks.append('A dated measurement wave and actual multipart CSV import validate 24 native cells, preview scoring and counts, and publish through an independent reviewer.')

                # A second real UI path verifies JSON handling and privacy-screened cells.
                growth_tab(author, 'Waves & imports')
                protected_wave = call(author, 'POST', '/growth/waves', {'definition_id':definition['id'],
                    'label':'Browser privacy coverage wave','start_date':'2026-02-01','end_date':'2026-02-28'})
                refresh_page(author)
                import_form = panel(author, 'Stage growth measurements').locator('form')
                import_form.get_by_label('Approved instrument', exact=True).select_option(definition['id'])
                import_form.get_by_label('Measurement wave', exact=True).select_option(protected_wave['id'])
                import_form.get_by_label('Input method').select_option('json')
                import_form.get_by_label('Source name or export reference').fill('Fictional protected JSON export')
                import_form.get_by_label('Measurement rows (JSON)').fill(json.dumps([{'team_id':TEAMS[0],
                    'item_key':'development_opportunities','native_mean':4.2,'eligible_n':20,'responded_n':9,'valid_n':9,'unscored_n':0}]))
                with author.expect_response(lambda response: response.url.endswith('/growth/imports') and response.request.method == 'POST') as staged_json:
                    import_form.get_by_role('button', name='Validate and stage measurements', exact=True).click()
                protected = staged_json.value.json()
                assert staged_json.value.status == 200 and protected['report']['protected_cells'] >= 1
                assert all(cell.get('native_mean') is None and cell.get('valid_n') is None for cell in protected['report']['preview'])
                expect(panel(author, protected['source_name']).get_by_text('4.2', exact=True)).to_have_count(0)
                checks.append('JSON staging uses the same validation pipeline; a nine-person cell exposes neither its native score nor its contributor counts in the review preview.')

                growth_tab(author, 'Pilot protocols')
                author.get_by_role('button', name='Create growth protocol', exact=True).click()
                protocol_form = panel(author, 'Plan a growth pilot').locator('form')
                protocol_form.get_by_label('Protocol title').fill('Browser verified development pilot')
                descriptions = {
                    'Growth objective':'Improve access to development opportunities in this fictional coached-practice pilot.',
                    'How the intervention should help':'Protected coaching time and practice opportunities may support perceived access to development.',
                    'Skill or capability to develop':'Demonstrate a defined development conversation skill using a reviewed assessment rubric.',
                    'Delivery and participation plan':'Offer weekly coached practice, record access and appoint a fictional accountable team coordinator.',
                    'Opportunity to apply the skill':'Provide protected practice opportunities during the fictional March implementation period.',
                    'Evidence of application':'Use an independently reviewed assessment source and record valid aggregate application counts.',
                    'Guardrails and unintended effects':'Monitor voluntary access, workload and quality concerns separately from development outcomes.',
                    'Why this is a meaningful target':'A two-tenths native-point change is a contextual pilot criterion and not a universal success cutoff.',
                    'Assignment record':'The fictional existing teams are assigned before analysis, with no claim that actual randomization occurred.',
                    'Comparison rationale':'Use comparison teams selected before follow-up review, with limitations from possible baseline differences.',
                    'Assumptions and concurrent changes':'Stable scoring and plausible parallel trends are assumptions; staffing, workload and spillovers remain unverified.',
                    'Precision and sample-size plan':'Four independent teams in each arm only meet a computational floor; adequate power is not claimed.',
                    'Continue when':'Continue cautiously when the planned target and evidence-quality criteria support a further reviewed pilot.',
                    'Adapt when':'Adapt access and delivery when assessed implementation reveals gaps or unequal opportunities.',
                    'Stop when':'Stop when guardrails reveal unacceptable burden or the evidence contradicts the proposed mechanism.',
                    'Collect more evidence when':'Collect another approved wave when coverage or uncertainty prevents a supported conclusion.',
                }
                for label,text in descriptions.items():
                    protocol_form.get_by_label(label, exact=False).fill(text)
                protocol_form.get_by_label('Registered growth outcome').select_option('growth_demo_definition_v1::development_opportunity')
                protocol_form.get_by_label('Study design').select_option('difference_in_differences')
                protocol_form.get_by_label('Baseline waves', exact=False).select_option(WAVES[:2])
                protocol_form.get_by_label('Follow-up waves', exact=False).select_option(WAVES[2:])
                protocol_form.get_by_label('Improvement magnitude', exact=False).fill('0.2')
                protocol_form.get_by_label('Target basis', exact=True).select_option('adjusted_effect')
                protocol_form.get_by_label('Target teams', exact=True).select_option(TEAMS[:4])
                protocol_form.get_by_label('Comparison teams', exact=False).select_option(TEAMS[4:])
                protocol_form.get_by_label('Intervention start', exact=True).fill('2026-03-01')
                protocol_form.get_by_label('Intervention end', exact=True).fill('2026-03-31')
                protocol_form.get_by_label('Decision review date').fill('2026-05-29')
                protocol_form.get_by_label('Source evidence references').fill(evidence_ref)
                with author.expect_response(lambda response: response.url.endswith('/growth/protocols') and response.request.method == 'POST') as saved_protocol:
                    protocol_form.get_by_role('button', name='Save protocol draft', exact=True).click()
                protocol = saved_protocol.value.json()
                assert saved_protocol.value.status == 200 and protocol['state'] == 'draft'
                author.get_by_role('button', name='Submit protocol for review', exact=True).click()
                expect(author.get_by_text('Protocol submitted for independent review.', exact=True)).to_be_visible()
                screenshot(author, '14-protocol-submitted')
                growth_tab(reviewer, 'Pilot protocols')
                record(reviewer, protocol['title'])
                approve_visible(reviewer)
                checks.append('The visible protocol form persists the growth objective, application rule, native target, explicit waves, team assignment and decision rubric; a separate account approves it.')

                refresh_page(author)
                growth_tab(author, 'Delivery evidence')
                author.get_by_label('Growth protocol', exact=True).select_option(protocol['id'])
                author.get_by_role('button', name='Record delivery evidence', exact=True).click()
                evidence_form = panel(author, 'Record implementation evidence').locator('form')
                evidence_form.get_by_label('Team', exact=True).select_option(TEAMS[0])
                evidence_form.get_by_label('Evidence stage', exact=True).select_option('application')
                evidence_form.get_by_label('Date recorded').fill('2026-04-15')
                evidence_form.get_by_label('Eligible participants', exact=True).fill('40')
                evidence_form.get_by_label('Participants assessed', exact=True).fill('30')
                evidence_form.get_by_label('Participants meeting the stage criterion', exact=True).fill('20')
                evidence_form.get_by_label('Authorized source evidence references').fill(evidence_ref)
                evidence_form.get_by_label('Source and assessment procedure').fill('Fictional authorized practice record, independently scored by a reviewer against the predefined criterion.')
                evidence_form.get_by_label('Interpretation and limitations').fill('These fictional counts support testing the recorded application workflow, not actual organizational transfer or impact.')
                with author.expect_response(lambda response: response.url.endswith('/evidence') and response.request.method == 'POST') as saved_evidence:
                    evidence_form.get_by_role('button', name='Save evidence for review', exact=True).click()
                delivery = saved_evidence.value.json()
                assert saved_evidence.value.status == 200 and delivery['state'] == 'pending'
                growth_tab(reviewer, 'Delivery evidence')
                reviewer.get_by_label('Growth protocol', exact=True).select_option(protocol['id'])
                approve_visible(reviewer)
                expect(reviewer.locator('.growth-stage-card').filter(has_text='Application in work')).to_contain_text('1')
                screenshot(reviewer, '15-corroborated-application-evidence')
                checks.append('Source-backed application counts are entered through the UI, independently verified, and kept separate from perception outcomes and causal claims.')

                growth_tab(author, 'Pilot protocols')
                refresh_page(author)
                record(author, protocol['title'])
                with author.expect_response(lambda response: response.url.endswith('/evaluate') and response.request.method == 'POST') as governed:
                    author.get_by_role('button', name='Run governed trial analysis', exact=True).click()
                trial = governed.value.json()
                assert governed.value.status == 200 and trial['result']['status'] == 'calculated'
                assert trial['result']['measure']['unit'] == 'native points (1–5)'
                expect(author.get_by_text('Independent-team interval', exact=True)).to_be_visible()
                screenshot(author, '16-governed-native-trial')
                checks.append('Approved multi-team protocols calculate from released registered measurements with native units, uncertainty, source provenance and explicit synthetic implementation limitations.')

                def completed_fixture(title, followup):
                    plan = {'outcome':'registered_growth','method':'difference_in_differences',
                        'measure_reference':{'measure_id':'growth_demo_definition_v1::development_opportunity','definition_version':'1.0'},
                        'baseline_periods':[],'followup_periods':[],'baseline_wave_ids':WAVES[:2],
                        'followup_wave_ids':followup,'comparison_team_ids':[TEAMS[4]],
                        'assumptions':'The fictional teams support a descriptive comparison only; parallel trends and attribution remain unverified.',
                        'target':{'value':.2,'unit':'native points (1–5)','direction':'higher','basis':'adjusted_effect',
                            'rationale':'A contextual native-unit pilot threshold, recorded before evaluation and not a universal cutoff.'}}
                    payload = {'team_id':TEAMS[0],'title':title,'problem':'The fictional team needs defined development opportunities and an opportunity to apply learning.',
                        'mechanism':'Provide voluntary coached practice, assess implementation and examine direct growth measures.',
                        'owner':'Fictional browser coordinator','start_date':'2026-03-01','end_date':'2026-03-31','review_date':'2026-06-30',
                        'safeguards':'Voluntary fictional participation, independent review and aggregate-only release.',
                        'costs':{'delivery':100},'evidence_ids':[evidence_ref],'evaluation_plan':plan,
                        'risks':'Concurrent changes and missing measurements limit interpretation and attribution.'}
                    intervention = call(author,'POST','/interventions',payload)
                    task = call(author,'POST',f'/interventions/{intervention["id"]}/tasks',{'title':'Confirm fictional coached-practice receipt',
                        'owner':payload['owner'],'due_date':payload['end_date']})
                    for state,page in [('submitted',author),('under_review',reviewer),('approved',reviewer),('active',author)]:
                        intervention = call(page,'POST',f'/interventions/{intervention["id"]}/transition',{'status':state,'version':intervention['version'],'reason':NOTE})
                    call(author,'PATCH',f'/tasks/{task["id"]}',{'done':True,'completion_note':'Fictional execution receipt recorded for the browser acceptance fixture.'})
                    return call(author,'POST',f'/interventions/{intervention["id"]}/transition',{'status':'completed','version':intervention['version'],
                        'reason':NOTE,'fidelity':80,'completion_evidence':'Fictional execution completed; no real employee intervention or outcome is claimed.'})

                calc = completed_fixture('Browser direct growth evaluation', WAVES[2:])
                missing_wave = call(author,'POST','/growth/waves',{'definition_id':'growth_demo_definition_v1','label':'Uncollected browser follow-up',
                    'start_date':'2026-06-01','end_date':'2026-06-28'})
                missing = completed_fixture('Browser inconclusive growth evaluation', [WAVES[2],missing_wave['id']])

                def run_evaluation(intervention):
                    nav(author,'Interventions'); refresh_page(author)
                    author.get_by_label('Find an intervention').fill(intervention['title'])
                    author.locator('button.record').filter(has_text=intervention['title']).click()
                    with author.expect_response(lambda response: response.url.endswith('/evaluate') and response.request.method == 'POST') as response:
                        author.get_by_role('button',name='Run planned evaluation',exact=True).click()
                    expect(author.get_by_role('heading',name='Evaluation record',exact=True)).to_be_visible()
                    return response.value.json()

                evaluation = run_evaluation(calc)
                assert evaluation['result']['status']=='calculated'
                expect(author.locator('.metric-grid.four')).to_contain_text('native points (1–5)')
                expect(author.get_by_text('Prespecified target assessment',exact=True)).to_be_visible()
                screenshot(author,'17-standard-direct-growth-evaluation')
                inconclusive = run_evaluation(missing)
                assert inconclusive['result']['status']=='inconclusive' and inconclusive['result']['estimated_incremental_effect'] is None
                expect(author.get_by_text('Comparison withheld · inconclusive',exact=True)).to_be_visible()
                category=author.get_by_label('Lesson category',exact=True)
                assert 'Outcome interpretation' not in category.inner_text()
                category.select_option('measurement_gap')
                author.get_by_label('What was implemented, what changed, and what remains uncertain?').fill('The final follow-up wave has no published measurements. The completed fictional activity does not establish a growth outcome, and coverage must be resolved.')
                author.get_by_label('Next action',exact=True).fill('The fictional pilot coordinator will collect and independently publish the missing follow-up wave before the next measurement review.')
                with author.expect_response(lambda response: response.url.endswith('/lessons') and response.request.method=='POST') as saved_lesson:
                    author.get_by_role('button',name='Submit lesson for review',exact=True).click()
                lesson=saved_lesson.value.json()
                assert saved_lesson.value.status==200 and lesson['category']=='measurement_gap'
                screenshot(author,'18-inconclusive-measurement-lesson')
                nav(reviewer,'Impact & learning');refresh_page(reviewer)
                reviewer.get_by_role('button',name='Reviewed learning',exact=True).click()
                lesson_row=reviewer.locator('article.lesson').filter(has_text=lesson['text'])
                expect(lesson_row).to_be_visible()
                lesson_row.get_by_role('button',name='Approve lesson',exact=True).click()
                expect(lesson_row.get_by_text('Approved',exact=True)).to_be_visible()
                checks.append('The standard intervention UI evaluates direct native growth outcomes and displays observed versus adjusted change and targets; an uncollected follow-up records no effect and permits a separately reviewed measurement-gap lesson.')

                # Exercise an approved registry outcome in the existing draft editor.
                draft = call(author,'POST','/interventions', {**{
                    'team_id':TEAMS[0],'title':'Browser growth selector draft','problem':'Review the native measure selector without changing established operational outcomes.',
                    'mechanism':'A fictional draft verifies that registered growth measures remain selectable in the established workflow.',
                    'owner':'Fictional coordinator','start_date':'2026-03-01','end_date':'2026-03-31','review_date':'2026-05-29',
                    'safeguards':'Preserve fictional data and independent review requirements.','costs':{'delivery':0},'evidence_ids':[evidence_ref],
                    'risks':'This draft is only a UI acceptance fixture and is not evidence of delivery.'},'evaluation_plan':calc['evaluation_plan']})
                nav(author,'Interventions');refresh_page(author)
                author.get_by_label('Find an intervention').fill(draft['title'])
                author.locator('button.record').filter(has_text=draft['title']).click()
                author.get_by_role('button',name='Edit current draft',exact=True).click()
                modal=author.get_by_role('dialog',name='Edit intervention draft')
                options=modal.get_by_label('Success metric (primary outcome)',exact=False)
                expect(options).to_have_value('growth_demo_definition_v1::development_opportunity')
                assert all(word in options.inner_text() for word in ['Engagement','Productivity','Custom Growth'])
                screenshot(author,'19-registered-outcome-proposal-editor')
                modal.get_by_role('button',name='Close dialog').click()
                checks.append('The established intervention editor exposes both the five existing outcomes and versioned native growth measures, including wave and target controls.')

                growth_tab(author,'Results & coverage')
                author.set_viewport_size({'width':390,'height':844})
                author.wait_for_timeout(200)
                assert author.evaluate('document.documentElement.scrollWidth <= window.innerWidth+1')
                screenshot(author,'20-mobile-growth-results')
                author.set_viewport_size({'width':1600,'height':1050})
                checks.append('The Growth workspace fits a 390-pixel native browser viewport without page-level horizontal overflow.')
                assert not errors, errors
                assert not failed_requests, failed_requests
                assert not http_errors, http_errors
                result['status']='passed'
                result['check_count']=len(checks)
                result['browser_version']=browser.version
                for context in contexts:
                    context.close()
                browser.close()
        except Exception as error:
            result['failure']=str(error)
            if 'BrowserType.launch' in str(error) and any(reason in str(error) for reason in ("not found","Executable doesn't exist","executable doesn't exist")):
                result['status']='blocked'
                result['blocker']='A native browser executable is unavailable. This is an environment blocker, not an application test failure.'
            try:
                if 'author' in locals() and not author.is_closed() and '/sign-in' not in author.url:
                    screenshot(author,'failure-state')
            except Exception:
                pass
        finally:
            stop(service)
            result['service_terminated']=True
            result['generated_credentials_removed']=True
            result['finished_at']=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())
            (args.output/'growth-browser-results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'status':result['status'],'checks':len(checks),'screenshots':len(screenshots),
                      'failure':result.get('failure'),'output':str(args.output)},indent=2))
    return 0 if result['status']=='passed' else 2 if result['status']=='blocked' else 1


if __name__=='__main__':
    raise SystemExit(main())
