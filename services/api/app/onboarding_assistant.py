"""Answer questions about the open import using its authorized validation report."""
import re
from dataclasses import dataclass, field

from fastapi import HTTPException

from .onboarding import FIELDS, dataset_questions, scoped_batch
from .question_understanding import ONBOARDING_REFERENCE, OUT_OF_CATALOG, matching_metrics, normalized
from .security import ANALYSTS, REVIEWERS

UPLOAD = r'\b(upload|file formats?|spreadsheet|xlsx|excel|csv|sample file|template)\b'
MAPPING = r'\b(mapp?ing|map|columns?|fields?|instrument|aliases?)\b'
QUALITY = r'\b(errors?|issues?|reject\w*|missing|withheld|suppress\w*|validation|validat\w*|fail\w*|coverage|block\w*)\b'
APPROVAL = r'\b(approv\w*|publish\w*|reviewer|reviewing|review(ed)?|release\w*)\b'
ANALYSIS = r'\b(analy[sz]\w*|answer\w*|measure\w*|support\w*|calculate|show|tell|compare|report|learn|insights?|track|enough)\b'
METRIC_KEYS = {'absence_rate': 'absence_days', 'turnover_rate': 'leavers'}
COVERAGE_KEYS = {row['question']: row['key'] for row in dataset_questions([])}


@dataclass
class Help:
    summary: str
    observations: list[str] = field(default_factory=list)
    steps: list[str] = field(default_factory=list)
    follow_ups: list[str] = field(default_factory=list)


def current_batch(db, user, context):
    if context is None or context.dataset_id is None:
        return None
    batch = scoped_batch(db, user, context.dataset_id)
    if batch.version != context.version:
        raise HTTPException(409, 'This dataset changed. Reopen it to ask about the latest validation or approval.')
    return batch


def coverage_keys(text):
    if re.search(r'\b(?:intervention|pilot)\b', text):
        return ['evaluation']
    if re.search(r'\b(?:feedback|comments|themes|sentiment)\b', text):
        return ['feedback']
    if re.search(r'\b(?:dimensions?|drivers?)\b', text) and not re.search(r'\b(?:associat\w*|correlat\w*|related|linked)\b', text):
        return ['dimensions']
    metrics = matching_metrics(text)
    if re.search(r'\b(?:associat\w*|correlat\w*|related|linked|relationship)\b', text):
        return ['association:'+METRIC_KEYS.get(metric, metric) for metric in metrics if metric != 'engagement']
    keys = []
    for metric in metrics:
        if metric == 'engagement' and re.search(r'\b(?:compar\w*|between)\b.*\bteams?\b|\bteams?\b.*\bcompar\w*\b', text):
            keys.append('engagement_comparison')
        elif metric == 'engagement' and re.search(r'\b(?:trend|chang\w*|over time|previous quarter)\b', text):
            keys.append('engagement_trend')
        else:
            keys.append(METRIC_KEYS.get(metric, metric))
    return keys


def coverage_help(batch, keys):
    if not batch or not batch.report:
        return Help('Coverage depends on the validated fields in the file.',
                    steps=['Validate a dataset, then ask what it can support.'])
    if batch.status == 'needs_changes':
        return validation_help(batch)
    report = batch.report
    rows = report['questions']
    if keys:
        rows = [row for row in rows if (row.get('key') or COVERAGE_KEYS.get(row['question'])) in keys]
        if not rows:
            return Help('The validation report has no coverage check for that analysis.',
                        steps=['Open Questions this dataset can answer to see the checks and required fields.'])
        return Help('The dataset’s validation report checked those measures.',
                    [f"{row['question']} {'Supported.' if row['available'] else row['requirements']}" for row in rows],
                    ['Select the dataset’s reporting quarter after approval to analyze released observations.']
                    if any(row['available'] for row in rows) else [])
    available = [row['question'] for row in rows if row['available']]
    return Help(f"Validation checked {report['released_rows']} eligible team-quarter records.",
                available[:6],
                ['Open Questions this dataset can answer for the full coverage report and the fields missing from unsupported analyses.'])


def validation_help(batch):
    if not batch or not batch.report:
        return Help('Validation checks the confirmed mapping and the values in the original file.',
                    steps=['Confirm the mappings, select the original file if prompted, and click Validate and preview.'])
    report = batch.report
    checks = list(dict.fromkeys(issue['message'] for issue in report['errors']))[:3]
    if checks:
        count = report['error_count']
        return Help(f"Validation found {count} issue{'s' if count != 1 else ''} to resolve before approval.",
                    checks, ['Correct the mappings and validate again. Stage a new file if the source values need editing.'])
    return Help('Validation cleared this dataset for review.',
                [f"{report['released_rows']} eligible team-quarter records",
                 f"{report['protected_groups']} groups withheld under the privacy threshold"],
                ['Review the mapped measures and coverage report before publication.'])


def approval_help(batch, user):
    if not batch or batch.status == 'uploaded':
        return Help('An independent reviewer can approve a dataset after validation.',
                    steps=['Confirm the mapping and click Validate and preview.'])
    if batch.status == 'needs_changes':
        return validation_help(batch)
    if batch.status == 'published':
        return Help('This dataset has been published.',
                    steps=['Open Dashboard and select the quarter and teams from the sample preview to analyze the released results.'])
    if user.id == batch.actor_id or user.role not in REVIEWERS:
        return Help('This dataset is ready for independent review.',
                    steps=['Ask a different authorized reviewer to open the dataset in Governance → Dataset onboarding.'])
    return Help('You can review this validated dataset.',
                steps=['Check the mappings and coverage, enter your review rationale, and choose Approve and publish.'])


def onboarding_help(db, user, request):
    text = normalized(request.question)
    batch = current_batch(db, user, request.onboarding_context)
    keys = coverage_keys(text)
    if OUT_OF_CATALOG.search(text) and re.search(ANALYSIS, text):
        return Help('The onboarding report covers registered workforce measures.',
                    steps=['Use Questions this dataset can answer to check the measures and required fields.'])
    if re.search(QUALITY, text) and re.search(r'\b(?:why|which|what|fix|resolve|how)\b', text) and batch and batch.status == 'needs_changes':
        return validation_help(batch)
    asks_coverage = re.search(ANALYSIS, text) and (keys or re.search(ONBOARDING_REFERENCE, text))
    if asks_coverage or (request.onboarding_context and keys and not re.search(MAPPING, text)):
        if not keys and re.search(r'\b(?:associat\w*|correlat\w*|related|linked|relationship)\b', text):
            return Help('Which outcome should I check for an association with engagement?',
                        steps=['Name productivity, operational quality, attendance, turnover or customer satisfaction.'])
        return coverage_help(batch, keys)
    if batch and re.search(r'\b(?:next|after upload|once i upload|where do i go|stuck)\b', text):
        return approval_help(batch, user)
    if re.search(UPLOAD, text):
        steps = ['Select a file under Dataset onboarding.']
        if user.org_id == 'org_demo':
            steps.append('Use Download sample CSV to practice with fictional data.')
        if user.role not in ANALYSTS:
            steps = ['Ask an account with upload access to stage the dataset.']
        return Help('Upload a UTF-8 CSV or a single-sheet Excel workbook up to 5 MB.',
                    ['Use a header row. Replace spreadsheet formulas with values before upload.'],
                    steps, ['Which fields are required?'])
    if re.search(MAPPING, text):
        if not batch:
            return Help('Every layout needs a registered team, reporting period, headcount and survey instrument.',
                        steps=['Include response counts for team aggregates or a pseudonymous respondent identifier for survey rows.',
                               'Select an active instrument during mapping if your file has no instrument column.'])
        mapping = batch.mapping or {'columns': batch.source.get('suggestions', {}),
                                    'profile': batch.source['suggested_profile']}
        profile, columns = mapping['profile'], mapping['columns']
        required = ['team', 'period', 'headcount', 'responses' if profile == 'aggregate' else 'respondent_id']
        if profile == 'respondent_long':
            required.extend(['survey_question', 'engagement_dimension', 'score'])
        if not mapping.get('instrument_id'):
            required.append('instrument')
        missing = [FIELDS[key][0] for key in required if not columns.get(key)]
        if missing:
            return Help('These required fields still need a mapping.',
                        missing, ['Select a source column for each required field. Select a registered survey instrument if the file has no instrument column.'])
        return Help('The required fields have matches in the current mapping.',
                    steps=['Review the matches and confirm the format and scale. Select Validate and preview to check the values and coverage.'])
    if re.search(QUALITY, text):
        return validation_help(batch)
    if re.search(APPROVAL, text) or re.search(r'\b(?:next|start|stuck|now|help)\b', text):
        if batch:
            return approval_help(batch, user)
        return Help('Start by staging a dataset.',
                    steps=['Choose a CSV or single-sheet Excel workbook in Dataset onboarding.'])
    return Help('I can help with the open dataset’s mapping, validation, coverage and approval process.',
                steps=['Ask about the step or measure you want to check.'])
