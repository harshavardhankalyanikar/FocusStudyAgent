view: app_classifications {
  sql_table_name: app_classifications ;;

  dimension: id {
    primary_key: yes
    type: string
    sql: ${TABLE}.id ;;
  }

  dimension: user_id {
    type: string
    sql: ${TABLE}.user_id ;;
  }

  dimension: package_name {
    type: string
    sql: ${TABLE}.package_name ;;
  }

  dimension: classification {
    type: string
    sql: ${TABLE}.classification ;;
  }

  dimension: daily_limit_minutes {
    type: number
    sql: ${TABLE}.daily_limit_minutes ;;
  }

  measure: monitored_apps_count {
    type: count
  }
}

view: application_catalog {
  sql_table_name: application_catalog ;;

  dimension: package_name {
    primary_key: yes
    type: string
    sql: ${TABLE}.package_name ;;
  }

  dimension: app_name {
    type: string
    sql: ${TABLE}.app_name ;;
  }

  dimension: default_category {
    type: string
    sql: ${TABLE}.default_category ;;
  }
}

view: agent_actions {
  sql_table_name: agent_actions ;;

  dimension: id {
    primary_key: yes
    type: string
    sql: ${TABLE}.id ;;
  }

  dimension: decision_id {
    type: string
    sql: ${TABLE}.decision_id ;;
  }

  dimension: action_type {
    type: string
    sql: ${TABLE}.action_type ;;
  }

  dimension: status {
    type: string
    sql: ${TABLE}.status ;;
  }

  measure: executed_actions_count {
    type: count
    filters: [status: "EXECUTED"]
  }
}

view: study_resources {
  sql_table_name: study_resources ;;

  dimension: id {
    primary_key: yes
    type: string
    sql: ${TABLE}.id ;;
  }

  dimension: name {
    type: string
    sql: ${TABLE}.name ;;
  }

  dimension: category {
    type: string
    sql: ${TABLE}.category ;;
  }

  dimension: subject {
    type: string
    sql: ${TABLE}.subject ;;
  }

  dimension: priority {
    type: number
    sql: ${TABLE}.priority ;;
  }
}
