REQUIRED_OBSERVATION_COUNTS = ('leavers', 'absence_days', 'scheduled_days', 'safety_incidents')
METRIC_INPUTS = {
    'engagement': 'at least eight releasable engagement dimensions and survey response counts',
    'participation': 'eligible headcount and survey response counts',
    'turnover_rate': 'voluntary departures and eligible headcount',
    'absence_rate': 'absence days and scheduled workdays',
    'productivity': 'a comparable standardized productivity index',
    'quality': 'recorded operational quality scores',
    'customer_satisfaction': 'recorded customer satisfaction scores',
    'safety_incidents': 'recorded safety incident counts',
}

DIMENSIONS = ['Recognition','Manager Support','Role Clarity','Workload and Well-being','Growth and Development',
              'Psychological Safety','Communication','Team Collaboration','Organizational Trust','Resources and Enablement']
THEMES = ['Workload','Manager support','Recognition','Career development','Communication','Role clarity','Collaboration','Resources']
METRICS = {
 'engagement': {'label':'Engagement index','unit':'points','denominator':'survey responses with non-missing engagement','definition':'Response-weighted mean of team engagement indices. Each team index is the mean of available dimension scores; at least 8 of 10 dimensions are required.','direction':'higher'},
 'participation': {'label':'Survey participation','unit':'%','denominator':'eligible headcount in released team-quarter cells','definition':'100 × survey responses / eligible headcount. Suppressed cells are excluded from numerator and denominator.','direction':'higher'},
 'turnover_rate': {'label':'Voluntary turnover','unit':'%','denominator':'average quarter headcount','definition':'100 × voluntary leavers / average quarter headcount. Not an individual attrition prediction.','direction':'lower'},
 'absence_rate': {'label':'Absenteeism','unit':'%','denominator':'scheduled working days','definition':'100 × absence days / scheduled working days.','direction':'lower'},
 'productivity': {'label':'Productivity index','unit':'index','denominator':'eligible headcount with available outcome','definition':'Headcount-weighted standardized output index. Use a common 100-point reference across teams before pooling.','direction':'higher'},
 'quality': {'label':'Operational quality','unit':'%','denominator':'eligible headcount with available outcome','definition':'Headcount-weighted operational quality score. This is not a pooled defect rate because inspected-unit counts are unavailable.','direction':'higher'},
 'customer_satisfaction': {'label':'Customer satisfaction','unit':'points','denominator':'eligible headcount with available outcome','definition':'Headcount-weighted customer satisfaction score. Customer response counts are unavailable.','direction':'higher'},
 'safety_incidents': {'label':'Safety incidents','unit':'count','denominator':'eligible released team-quarter cells','definition':'Sum of recorded safety incidents. No causal interpretation.','direction':'lower'},
 'teams_attention': {'label':'Teams requiring review','unit':'teams','denominator':'rankable teams','definition':'Count of eligible teams with attention score at least 35; configurable composite, not a risk probability.','direction':'lower'},
 'active_interventions': {'label':'Active interventions','unit':'actions','denominator':'authorized intervention records','definition':'Interventions in active state, as of current workflow state (not historical quarter).','direction':'neutral'},
 'completion_rate': {'label':'Intervention completion','unit':'%','denominator':'approved, active, completed, evaluated and closed interventions','definition':'100 × (completed + evaluated + closed) / approved-or-later interventions. Current workflow state.','direction':'higher'}
}
ATTENTION_WEIGHTS = {'deterioration':.40,'persistence':.15,'operational':.25,'dimensions':.20}
ANALYSIS_METRICS = ('engagement', 'participation', 'productivity', 'quality', 'absence_rate',
                    'turnover_rate', 'customer_satisfaction', 'safety_incidents')
ASSOCIATION_OUTCOMES = ('productivity', 'quality', 'absence_rate', 'turnover_rate', 'customer_satisfaction')
CHART_REGISTRY = ['engagement_trend','business_outcome_trend','department_comparison','team_comparison','dimension_heatmap',
 'attention_matrix','theme_prevalence','theme_trend','workforce_outcomes','participation_coverage','operational_scatter',
 'engagement_productivity_quadrant','dimension_association','metric_distributions','tenure_distribution','intervention_portfolio','evaluation_comparison','roi_scenarios']
