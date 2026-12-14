view: agent_decisions {
  sql_table_name: agent_decisions ;;

  dimension: id {
    primary_key: yes
    type: string
    sql: ${TABLE}.id ;;
  }

  dimension: user_id {
    type: string
    sql: ${TABLE}.user_id ;;
  }

  dimension: device_id {
    type: string
    sql: ${TABLE}.device_id ;;
  }

  dimension: package_name {
    type: string
    sql: ${TABLE}.package_name ;;
  }

  dimension: action {
    type: string
    sql: ${TABLE}.action ;;
  }

  dimension: rule_triggered {
    type: string
    sql: ${TABLE}.rule_triggered ;;
  }

  dimension: explanation {
    type: string
    sql: ${TABLE}.explanation ;;
  }

  dimension_group: evaluated {
    type: time
    timeframes: [raw, time, date, week, month]
    sql: ${TABLE}.timestamp ;;
  }

  measure: total_decisions {
    type: count
  }

  measure: interruption_count {
    type: count
    filters: [action: "INTERRUPT"]
  }

  measure: allow_count {
    type: count
    filters: [action: "ALLOW"]
  }

  measure: interruption_rate_pct {
    type: number
    sql: CASE WHEN ${total_decisions} > 0 THEN ROUND((${interruption_count} * 100.0) / ${total_decisions}, 1) ELSE 0 END ;;
    value_format: "0.0\"%\""
  }
}
