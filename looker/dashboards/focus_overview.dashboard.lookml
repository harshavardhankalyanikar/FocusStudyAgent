- dashboard: focus_overview
  title: FocusStudyAgent Productivity & Interruption Overview
  layout: newspaper
  preferred_viewer: dashboards-next
  description: "Real-time monitoring of study time, distracting usage, and autonomous AI agent interventions."

  elements:
    - title: Total Focus & Educational Time (Mins)
      name: Total Focus & Educational Time
      model: focus_study_agent
      explore: usage_records
      type: single_value
      fields: [usage_records.educational_minutes]
      limit: 500
      row: 0
      col: 0
      width: 6
      height: 4

    - title: Distracting Screen Time (Mins)
      name: Distracting Screen Time
      model: focus_study_agent
      explore: usage_records
      type: single_value
      fields: [usage_records.distracting_minutes]
      limit: 500
      row: 0
      col: 6
      width: 6
      height: 4

    - title: Autonomous Agent Interventions
      name: Autonomous Agent Interventions
      model: focus_study_agent
      explore: agent_decisions
      type: single_value
      fields: [agent_decisions.interruption_count]
      limit: 500
      row: 0
      col: 12
      width: 6
      height: 4

    - title: Focus Efficiency Ratio
      name: Focus Efficiency Ratio
      model: focus_study_agent
      explore: usage_records
      type: single_value
      fields: [usage_records.focus_ratio_pct]
      limit: 500
      row: 0
      col: 18
      width: 6
      height: 4

    - title: Educational vs Distracting Usage by App
      name: Educational vs Distracting Usage by App
      model: focus_study_agent
      explore: usage_records
      type: looker_bar
      fields: [application_catalog.app_name, app_classifications.classification, usage_records.total_usage_minutes]
      sorts: [usage_records.total_usage_minutes desc]
      limit: 20
      row: 4
      col: 0
      width: 12
      height: 8

    - title: Daily Focus vs Distraction Trend
      name: Daily Focus vs Distraction Trend
      model: focus_study_agent
      explore: usage_records
      type: looker_line
      fields: [usage_records.usage_date, usage_records.educational_minutes, usage_records.distracting_minutes]
      sorts: [usage_records.usage_date asc]
      limit: 30
      row: 4
      col: 12
      width: 12
      height: 8

    - title: Agent Policy Decision Audit Trail
      name: Agent Policy Decision Audit Trail
      model: focus_study_agent
      explore: agent_decisions
      type: looker_grid
      fields: [agent_decisions.evaluated_time, application_catalog.app_name, agent_decisions.rule_triggered, agent_decisions.action, agent_decisions.explanation]
      sorts: [agent_decisions.evaluated_time desc]
      limit: 50
      row: 12
      col: 0
      width: 24
      height: 8
