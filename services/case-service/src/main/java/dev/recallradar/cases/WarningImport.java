package dev.recallradar.cases;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

/**
 * Turns new warnings into cases. Running it twice changes nothing. It is one transaction, so a new
 * case never lacks its first line in the audit trail.
 */
@Component
class WarningImport {

    private final JdbcClient db;
    private final String table;

    WarningImport(JdbcClient db, @Value("${recall-radar.warnings-table}") String table) {
        this.db = db;
        this.table = table;
    }

    @Scheduled(fixedDelayString = "PT1H")
    @Transactional
    public void run() {
        // A warning belongs to the case that already covers its model year. If nobody has worked on
        // that case yet, it follows the warning. Otherwise it stays as the person has seen it.
        db.sql("""
                UPDATE cases c SET model_year = w.model_year
                FROM %s w
                WHERE (c.make, c.model, c.part) = (w.make, w.model, w.component_group)
                  AND c.context -> 'model_years' @> to_jsonb(w.model_year)
                  AND c.month < w.month AND c.status = 'NEW'
                """.formatted(table)).update();
        db.sql("""
                WITH imported AS (
                    INSERT INTO cases (make, model, model_year, part, month, place, score, reasons,
                                       last_3_months, last_12_months, crashes, fires, injured,
                                       context)
                    SELECT make, model, model_year, component_group, month, place, score,
                           ARRAY(SELECT jsonb_array_elements_text(reasons)),
                           last_3_months, last_12_months, crashes, fires, injured,
                           jsonb_strip_nulls(jsonb_build_object(
                               'model_years', model_years,
                               'built', built, 'built_until', built_until, 'usual', usual,
                               'investigation', investigation,
                               'investigation_opened', investigation_opened,
                               'investigation_subject', investigation_subject))
                    FROM %s w
                    WHERE NOT EXISTS (
                        SELECT FROM cases c
                        WHERE (c.make, c.model, c.part) = (w.make, w.model, w.component_group)
                          AND c.context -> 'model_years' @> to_jsonb(w.model_year)
                          AND c.model_year <> w.model_year)
                    ON CONFLICT (make, model, model_year, part) DO UPDATE SET
                        month = EXCLUDED.month, place = EXCLUDED.place, score = EXCLUDED.score,
                        reasons = EXCLUDED.reasons, last_3_months = EXCLUDED.last_3_months,
                        last_12_months = EXCLUDED.last_12_months, crashes = EXCLUDED.crashes,
                        fires = EXCLUDED.fires, injured = EXCLUDED.injured,
                        context = EXCLUDED.context
                    WHERE cases.month < EXCLUDED.month
                    RETURNING id, xmax = 0 AS is_new
                )
                INSERT INTO events (case_id, actor, action, draft)
                SELECT id, 'recall-radar', 'WARNED', 0 FROM imported WHERE is_new
                """.formatted(table)).update();
    }
}
