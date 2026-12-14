view: usage_records {
  sql_table_name: usage_records ;;

  dimension: id {
    primary_key: yes
    type: string
    sql: ${TABLE}.id ;;
  }

  dimension: device_id {
    type: string
    sql: ${TABLE}.device_id ;;
  }

  dimension: package_name {
    type: string
    sql: ${TABLE}.package_name ;;
  }

  dimension_group: usage {
    type: time
    timeframes: [raw, date, week, month, year]
    convert_tz: no
    datatype: date
    sql: ${TABLE}.usage_date ;;
  }

  dimension: duration_seconds {
    type: number
    sql: ${TABLE}.duration_seconds ;;
  }

  dimension: session_count {
    type: number
    sql: ${TABLE}.session_count ;;
  }

  measure: total_usage_minutes {
    type: sum
    sql: ROUND(${duration_seconds} / 60.0, 2) ;;
    value_format_name: decimal_1
  }

  measure: total_sessions {
    type: sum
    sql: ${session_count} ;;
  }

  measure: distracting_minutes {
    type: sum
    sql: CASE WHEN ${app_classifications.classification} = 'DISTRACTING' THEN ROUND(${duration_seconds} / 60.0, 2) ELSE 0 END ;;
    value_format_name: decimal_1
  }

  measure: educational_minutes {
    type: sum
    sql: CASE WHEN ${app_classifications.classification} = 'EDUCATIONAL' THEN ROUND(${duration_seconds} / 60.0, 2) ELSE 0 END ;;
    value_format_name: decimal_1
  }

  measure: focus_ratio_pct {
    type: number
    sql: CASE WHEN ${total_usage_minutes} > 0 THEN ROUND((${educational_minutes} * 100.0) / ${total_usage_minutes}, 1) ELSE 0 END ;;
    value_format: "0.0\"%\""
  }
}
