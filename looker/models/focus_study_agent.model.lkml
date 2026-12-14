connection: "focus_study_agent_sqlite"

include: "/views/*.view.lkml"
include: "/dashboards/*.dashboard.lookml"

explore: usage_records {
  label: "Mobile App Usage Telemetry"
  description: "Explore daily foreground app durations, session frequency, and distracting vs educational classifications."

  join: devices {
    type: left_outer
    sql_on: ${usage_records.device_id} = ${devices.id} ;;
    relationship: many_to_one
  }

  join: application_catalog {
    type: left_outer
    sql_on: ${usage_records.package_name} = ${application_catalog.package_name} ;;
    relationship: many_to_one
  }

  join: app_classifications {
    type: left_outer
    sql_on: ${usage_records.package_name} = ${app_classifications.package_name} AND ${devices.user_id} = ${app_classifications.user_id} ;;
    relationship: many_to_one
  }
}

explore: agent_decisions {
  label: "AI Agent Interruption Decisions"
  description: "Audit autonomous policy evaluations, triggered deterministic rules, and executed companion interventions."

  join: agent_actions {
    type: left_outer
    sql_on: ${agent_decisions.id} = ${agent_actions.decision_id} ;;
    relationship: one_to_many
  }

  join: devices {
    type: left_outer
    sql_on: ${agent_decisions.device_id} = ${devices.id} ;;
    relationship: many_to_one
  }

  join: application_catalog {
    type: left_outer
    sql_on: ${agent_decisions.package_name} = ${application_catalog.package_name} ;;
    relationship: many_to_one
  }
}

explore: study_sessions {
  label: "Focus & Study Sessions"
  description: "Track active deep-work sessions, completed durations, and linked educational study resources."

  join: study_resources {
    type: left_outer
    sql_on: ${study_sessions.resource_id} = ${study_resources.id} ;;
    relationship: many_to_one
  }
}
