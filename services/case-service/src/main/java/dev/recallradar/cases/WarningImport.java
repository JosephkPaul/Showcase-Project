package dev.recallradar.cases;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

/** Turns new warnings into cases. Running it twice changes nothing. */
@Component
class WarningImport {

    private final JdbcClient db;
    private final String table;

    WarningImport(JdbcClient db, @Value("${recall-radar.warnings-table}") String table) {
        this.db = db;
        this.table = table;
    }

    @Scheduled(fixedDelayString = "PT1H")
    public void run() {
        // One statement is one transaction: a new case never lacks its first line in the trail.
        db.sql("""
                WITH imported AS (
                    INSERT INTO cases (make, model, model_year, part, month, place, score, reasons,
                                       last_3_months, last_12_months, crashes, fires, injured)
                    SELECT make, model, model_year, component_group, month, place, score,
                           ARRAY(SELECT jsonb_array_elements_text(reasons)),
                           last_3_months, last_12_months, crashes, fires, injured
                    FROM %s
                    ON CONFLICT (make, model, model_year, part) DO UPDATE SET
                        month = EXCLUDED.month, place = EXCLUDED.place, score = EXCLUDED.score,
                        reasons = EXCLUDED.reasons, last_3_months = EXCLUDED.last_3_months,
                        last_12_months = EXCLUDED.last_12_months, crashes = EXCLUDED.crashes,
                        fires = EXCLUDED.fires, injured = EXCLUDED.injured
                    WHERE cases.month < EXCLUDED.month
                    RETURNING id, xmax = 0 AS is_new
                )
                INSERT INTO events (case_id, actor, action, draft)
                SELECT id, 'recall-radar', 'WARNED', 0 FROM imported WHERE is_new
                """.formatted(table)).update();
    }
}
