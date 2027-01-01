package dev.recallradar.cases;

import dev.recallradar.cases.Case.Decision;
import dev.recallradar.cases.Case.Status;
import dev.recallradar.cases.CaseDetails.Event;
import dev.recallradar.cases.CaseDetails.Similar;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.LocalDate;
import java.util.List;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** The rules for cases. Each change and its line in the audit trail are one transaction. */
@Service
@Transactional
public class Cases {

    public static class NotFound extends RuntimeException {}

    /** Somebody else was faster, or this step is not possible now. */
    public static class Conflict extends RuntimeException {}

    /**
     * Measured with evaluation/likeness.py: 72% of the pairs of drafts about the same warning are
     * at least this alike, but only 0.4% of the pairs about different parts.
     */
    private static final double SIMILAR = 0.88;

    private final JdbcClient db;
    private final JsonMapper json;

    Cases(JdbcClient db, JsonMapper json) {
        this.db = db;
        this.json = json;
    }

    @Transactional(readOnly = true)
    public List<Case> all() {
        return db.sql("SELECT * FROM cases ORDER BY month DESC, place").query(this::read).list();
    }

    @Transactional(readOnly = true)
    public CaseDetails one(long id) {
        Case found = db.sql("SELECT * FROM cases WHERE id = ?").param(id)
                .query(this::read).optional().orElseThrow(NotFound::new);
        JsonNode content = db.sql("SELECT content FROM drafts WHERE case_id = ? AND number = ?")
                .params(id, found.draft()).query(String.class).optional()
                .map(json::readTree).orElse(null);
        List<Event> events = db.sql("""
                SELECT at, actor, action, draft, note FROM events WHERE case_id = ? ORDER BY id""")
                .param(id).query(Event.class).list();
        return new CaseDetails(found, content, events, similarTo(found));
    }

    /** The agents can only add a draft, and only when a person has not decided yet. */
    public int addDraft(long id, String actor, JsonNode content, List<Double> embedding) {
        int number = db.sql("""
                UPDATE cases SET status = 'DRAFTED', draft = draft + 1
                WHERE id = ? AND status IN ('NEW', 'SENT_BACK') RETURNING draft""")
                .param(id).query(Integer.class).optional().orElseThrow(() -> refusal(id));
        db.sql("INSERT INTO drafts VALUES (?, ?, ?::jsonb, ?::vector)")
                .params(id, number, content.toString(), embedding.toString()).update();
        log(id, actor, Status.DRAFTED, number, null);
        return number;
    }

    /** {@code draft} is the draft that the person has read. If there is a newer one, we refuse. */
    public void decide(long id, String actor, Decision decision, int draft, String note) {
        int changed = db.sql("""
                UPDATE cases SET status = ? WHERE id = ? AND status = 'DRAFTED' AND draft = ?""")
                .params(decision.status.name(), id, draft).update();
        if (changed == 0) {
            throw refusal(id);
        }
        log(id, actor, decision.status, draft, note);
    }

    private void log(long id, String actor, Status action, int draft, String note) {
        db.sql("INSERT INTO events (case_id, actor, action, draft, note) VALUES (?, ?, ?, ?, ?)")
                .params(id, actor, action.name(), draft, note).update();
    }

    private RuntimeException refusal(long id) {
        boolean exists = db.sql("SELECT EXISTS (SELECT FROM cases WHERE id = ?)").param(id)
                .query(Boolean.class).single();
        return exists ? new Conflict() : new NotFound();
    }

    /** With a few thousand cases, comparing with every one takes milliseconds. No index needed. */
    private List<Similar> similarTo(Case about) {
        return db.sql("""
                SELECT c.id, c.make, c.model, c.model_year, c.part, c.status,
                       d.content -> 'case' ->> 'failure' AS failure,
                       (SELECT note FROM events WHERE case_id = c.id ORDER BY id DESC LIMIT 1) AS note,
                       1 - (d.embedding <=> mine.embedding) AS likeness
                FROM drafts mine
                JOIN drafts d ON 1 - (d.embedding <=> mine.embedding) >= :similar
                JOIN cases c ON c.id = d.case_id AND c.draft = d.number AND c.id <> mine.case_id
                WHERE mine.case_id = :id AND mine.number = :draft AND c.status IN ('OPENED', 'CLOSED')
                ORDER BY likeness DESC LIMIT 3""")
                .param("id", about.id()).param("draft", about.draft()).param("similar", SIMILAR)
                .query(Similar.class).list();
    }

    private Case read(ResultSet row, int number) throws SQLException {
        return new Case(
                row.getLong("id"), row.getString("make"), row.getString("model"),
                row.getInt("model_year"), row.getString("part"),
                row.getObject("month", LocalDate.class), row.getInt("place"),
                row.getDouble("score"), List.of((String[]) row.getArray("reasons").getArray()),
                row.getInt("last_3_months"), row.getInt("last_12_months"),
                row.getInt("crashes"), row.getInt("fires"), row.getInt("injured"),
                Status.valueOf(row.getString("status")), row.getInt("draft"),
                json.readTree(row.getString("context")));
    }
}
