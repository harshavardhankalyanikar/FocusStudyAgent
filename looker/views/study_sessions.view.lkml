view: study_sessions {
  sql_table_name: study_sessions ;;

  dimension: id {
    primary_key: yes
    type: string
    sql: ${TABLE}.id ;;
  }

  dimension: user_id {
    type: string
    sql: ${TABLE}.user_id ;;
  }

  dimension: resource_id {
    type: string
    sql: ${TABLE}.resource_id ;;
  }

  dimension: subject {
    type: string
    sql: ${TABLE}.subject ;;
  }

  dimension_group: started {
    type: time
    timeframes: [raw, time, date, week, month]
    sql: ${TABLE}.start_time ;;
  }

  dimension: duration_minutes {
    type: number
    sql: ${TABLE}.duration_minutes ;;
  }

  dimension: is_completed {
    type: yesno
    sql: ${TABLE}.is_completed ;;
  }

  measure: total_study_minutes {
    type: sum
    sql: ${duration_minutes} ;;
  }

  measure: total_study_hours {
    type: number
    sql: ROUND(${total_study_minutes} / 60.0, 2) ;;
    value_format_name: decimal_2
  }

  measure: completed_sessions_count {
    type: count
    filters: [is_completed: "yes"]
  }
}
