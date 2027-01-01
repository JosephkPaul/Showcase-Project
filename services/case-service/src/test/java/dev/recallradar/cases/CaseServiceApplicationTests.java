package dev.recallradar.cases;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.hamcrest.Matchers.contains;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.httpBasic;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.ResultActions;
import org.springframework.test.web.servlet.request.RequestPostProcessor;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.postgresql.PostgreSQLContainer;
import org.testcontainers.utility.DockerImageName;

@SpringBootTest(properties = {"INVESTIGATOR_PASSWORD=for-tests", "AGENT_PASSWORD=for-tests-too"})
@AutoConfigureMockMvc
@Testcontainers
class CaseServiceApplicationTests {

    @Container
    @ServiceConnection
    static final PostgreSQLContainer POSTGRES = new PostgreSQLContainer(
            DockerImageName.parse("pgvector/pgvector:pg17").asCompatibleSubstituteFor("postgres"));

    private static final RequestPostProcessor AGENTS = httpBasic("agents", "for-tests-too");
    private static final RequestPostProcessor PERSON = user("investigator").roles("INVESTIGATOR");

    @Autowired
    private MockMvc mvc;

    @Autowired
    private JdbcTemplate jdbc;

    @Autowired
    private WarningImport warnings;

    private long id;

    @BeforeEach
    void oneNewCase() {
        // The trail refuses to be deleted. Only the owner of the table can switch that off.
        jdbc.execute("""
                SET session_replication_role = replica;
                TRUNCATE warnings, cases, drafts, events;
                SET session_replication_role = DEFAULT""");
        id = newCase("MODEL Y", 1);
    }

    private long newCase(String model, int place) {
        jdbc.update("""
                INSERT INTO warnings VALUES ('TESLA', ?, 2026, 'BACK OVER PREVENTION', '2026-11-01',
                    ?, 0.7, '["how new the vehicle is"]', 17, 31, 19, 0, 1, '[2025, 2026]',
                    250000, '2026-06-30', 0.1, 'PE26001', '2026-10-01', 'The image is lost')""",
                model, place);
        warnings.run();
        return jdbc.queryForObject("SELECT id FROM cases WHERE model = ?", Long.class, model);
    }

    private ResultActions draft(long id, RequestPostProcessor who) throws Exception {
        return draft(id, 1, who);
    }

    /** {@code likeness} tells how similar the failure is to that of all drafts with a 1. */
    private ResultActions draft(long id, double likeness, RequestPostProcessor who) throws Exception {
        List<Double> embedding = new ArrayList<>(Collections.nCopies(384, 0.0));
        embedding.set(0, likeness);
        embedding.set(1, Math.sqrt(1 - likeness * likeness));
        return draft(id, """
                {"content": {"case": {"failure": "The camera image is lost."}}, "embedding": %s}"""
                .formatted(embedding), who);
    }

    private ResultActions draft(long id, String body, RequestPostProcessor who) throws Exception {
        return mvc.perform(post("/api/cases/{id}/drafts", id).with(who)
                .contentType(MediaType.APPLICATION_JSON).content(body));
    }

    private ResultActions decide(long id, String decision, int draft, RequestPostProcessor who)
            throws Exception {
        return decide(id, decision, draft, "Same circuit board", who, csrf());
    }

    private ResultActions decide(long id, String decision, int draft, String note,
            RequestPostProcessor who, RequestPostProcessor website) throws Exception {
        String body = """
                {"decision": "%s", "draft": %d, "note": "%s"}""".formatted(decision, draft, note);
        return mvc.perform(post("/api/cases/{id}/decisions", id).with(who).with(website)
                .contentType(MediaType.APPLICATION_JSON).content(body));
    }

    private ResultActions read(long id) throws Exception {
        return mvc.perform(get("/api/cases/{id}", id).with(PERSON)).andExpect(status().isOk());
    }

    @Test
    void readyWhenDatabaseIsReachable() throws Exception {
        mvc.perform(get("/actuator/health/readiness"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("UP"));
    }

    @Test
    void fromWarningToDecision() throws Exception {
        draft(id, AGENTS).andExpect(status().isOk()).andExpect(jsonPath("$.draft").value(1));
        decide(id, "SEND_BACK", 1, PERSON).andExpect(status().isOk());
        draft(id, AGENTS).andExpect(jsonPath("$.draft").value(2));
        decide(id, "OPEN", 2, PERSON).andExpect(jsonPath("$.about.status").value("OPENED"));

        read(id)
                .andExpect(jsonPath("$.about.last_3_months").value(17))
                .andExpect(jsonPath("$.content.case.failure").value("The camera image is lost."))
                .andExpect(jsonPath("$.events[*].action").value(
                        contains("WARNED", "DRAFTED", "SENT_BACK", "DRAFTED", "OPENED")))
                .andExpect(jsonPath("$.events[4].actor").value("investigator"))
                .andExpect(jsonPath("$.events[4].note").value("Same circuit board"));
    }

    @Test
    void nobodyDecidesAboutADraftThatTheyHaveNotRead() throws Exception {
        draft(id, AGENTS);
        decide(id, "SEND_BACK", 1, PERSON);
        draft(id, AGENTS);

        decide(id, "OPEN", 1, PERSON).andExpect(status().isConflict());
        read(id).andExpect(jsonPath("$.about.status").value("DRAFTED"));
    }

    @ParameterizedTest
    @ValueSource(strings = {"OPEN", "CLOSE"})
    void aDecisionIsFinal(String decision) throws Exception {
        draft(id, AGENTS);
        decide(id, decision, 1, PERSON).andExpect(status().isOk());

        draft(id, AGENTS).andExpect(status().isConflict());
        decide(id, decision.equals("OPEN") ? "CLOSE" : "OPEN", 1, PERSON).andExpect(status().isConflict());
        read(id).andExpect(jsonPath("$.events.length()").value(3));
    }

    @Test
    void agentsCannotReplaceADraftWhileAPersonReadsIt() throws Exception {
        draft(id, AGENTS);
        draft(id, AGENTS).andExpect(status().isConflict());
    }

    @Test
    void aDraftThatTheDatabaseRefusesLeavesNoTrace() throws Exception {
        // PostgreSQL stores no text with a zero in it. By then, the case already has a new status.
        String body = "{\"content\": \"\\u0000\", \"embedding\": %s}".formatted(Collections.nCopies(384, 1.0));
        assertThatThrownBy(() -> draft(id, body, AGENTS)).hasMessageContaining("Unicode");
        read(id)
                .andExpect(jsonPath("$.about.status").value("NEW"))
                .andExpect(jsonPath("$.about.draft").value(0));
    }

    @Test
    void aCaseThatDoesNotExistIsNotFound() throws Exception {
        long unknown = id + 1;
        mvc.perform(get("/api/cases/{id}", unknown).with(PERSON)).andExpect(status().isNotFound());
        draft(unknown, AGENTS).andExpect(status().isNotFound());
        decide(unknown, "OPEN", 1, PERSON).andExpect(status().isNotFound());
    }

    @Test
    void theListStartsWithTheFirstPlaceOfTheNewestMonth() throws Exception {
        newCase("MODEL S", 3);
        newCase("MODEL 3", 2);
        jdbc.update("UPDATE warnings SET month = '2026-12-01' WHERE model = 'MODEL S'");
        warnings.run();
        mvc.perform(get("/api/cases").with(PERSON))
                .andExpect(jsonPath("$[*].model").value(contains("MODEL S", "MODEL Y", "MODEL 3")));
    }

    @Test
    void agentsCannotDecideAndPeopleCannotWriteDrafts() throws Exception {
        draft(id, PERSON).andExpect(status().isForbidden());
        draft(id, AGENTS).andExpect(status().isOk());
        decide(id, "OPEN", 1, AGENTS).andExpect(status().isForbidden());
    }

    @Test
    void strangersSeeNothing() throws Exception {
        mvc.perform(get("/api/cases")).andExpect(status().isUnauthorized());
        mvc.perform(get("/api/session").with(AGENTS)).andExpect(status().isForbidden());
        // With this header, the browser would open its own window and ask for the password.
        mvc.perform(get("/api/cases").with(httpBasic("agents", "wrong")))
                .andExpect(status().isUnauthorized())
                .andExpect(header().doesNotExist("WWW-Authenticate"));
    }

    @Test
    void whatNobodyAllowedIsClosed() throws Exception {
        mvc.perform(get("/actuator/env")).andExpect(status().isUnauthorized());
        mvc.perform(get("/api/something-new").with(PERSON)).andExpect(status().isForbidden());
    }

    @Test
    void anotherWebsiteCannotDecideInTheNameOfAPerson() throws Exception {
        draft(id, AGENTS);
        RequestPostProcessor withoutProof = request -> request;
        decide(id, "OPEN", 1, "Same circuit board", PERSON, withoutProof).andExpect(status().isForbidden());
    }

    @Test
    void aPersonSignsInWithAPassword() throws Exception {
        mvc.perform(post("/api/login").with(csrf()).param("username", "investigator").param("password", "for-tests"))
                .andExpect(status().isNoContent());
        mvc.perform(post("/api/login").with(csrf()).param("username", "investigator").param("password", "wrong"))
                .andExpect(status().isUnauthorized());
        mvc.perform(post("/api/login").param("username", "investigator").param("password", "for-tests"))
                .andExpect(status().isForbidden());
    }

    @Test
    void aDecisionNeedsAReasonOfAUsefulLength() throws Exception {
        draft(id, AGENTS);
        for (String note : List.of(" ", "x".repeat(2001))) {
            decide(id, "OPEN", 1, note, PERSON, csrf()).andExpect(status().isBadRequest());
        }
        decide(id, "OPEN", 1, "x".repeat(2000), PERSON, csrf()).andExpect(status().isOk());
    }

    @Test
    void aDraftNeedsAllItsParts() throws Exception {
        String numbers = Collections.nCopies(384, 1.0).toString();
        draft(id, "{\"embedding\": %s}".formatted(numbers), AGENTS).andExpect(status().isBadRequest());
        draft(id, "{\"content\": {}, \"embedding\": [1.0, 2.0]}", AGENTS).andExpect(status().isBadRequest());
    }

    @Test
    void decidedCasesWithASimilarFailureAreShown() throws Exception {
        long sister = newCase("MODEL 3", 2);
        long other = newCase("MODEL S", 3);
        for (long one : List.of(id, sister)) {
            draft(one, AGENTS);
        }
        draft(other, 0, AGENTS);
        read(sister).andExpect(jsonPath("$.similar").isEmpty());

        decide(id, "OPEN", 1, PERSON);
        decide(other, "OPEN", 1, PERSON);

        read(sister)
                .andExpect(jsonPath("$.similar.length()").value(1))
                .andExpect(jsonPath("$.similar[0].model").value("MODEL Y"))
                .andExpect(jsonPath("$.similar[0].note").value("Same circuit board"));

        // A closed case helps too. No case is similar to itself.
        decide(sister, "CLOSE", 1, PERSON);
        read(sister).andExpect(jsonPath("$.similar[*].model").value(contains("MODEL Y")));
        read(id).andExpect(jsonPath("$.similar[*].model").value(contains("MODEL 3")));
    }

    @Test
    void theMostSimilarCaseComesFirst() throws Exception {
        draft(id, AGENTS);
        for (double likeness : List.of(0.90, 0.99, 0.80)) {
            long other = newCase("ALIKE " + likeness, 2);
            draft(other, likeness, AGENTS);
            decide(other, "OPEN", 1, PERSON);
        }
        read(id).andExpect(jsonPath("$.similar[*].model").value(contains("ALIKE 0.99", "ALIKE 0.9")));
    }

    @Test
    void onlyTheNewestDraftOfACaseIsCompared() throws Exception {
        draft(id, AGENTS);
        decide(id, "SEND_BACK", 1, PERSON);
        draft(id, 0, AGENTS);
        decide(id, "OPEN", 2, PERSON);

        long other = newCase("MODEL 3", 2);
        draft(other, AGENTS);
        read(other).andExpect(jsonPath("$.similar").isEmpty());
    }

    @Test
    void theNextMonthUpdatesACaseButKeepsItsStatus() throws Exception {
        draft(id, AGENTS);
        jdbc.update("""
                UPDATE warnings SET month = '2026-12-01', place = 2, score = 0.3, reasons = '["a jump"]',
                    last_3_months = 25, last_12_months = 40, crashes = 5, fires = 6, injured = 7""");
        warnings.run();
        // Nothing happens when the same list comes again, or an older one.
        warnings.run();
        jdbc.update("UPDATE warnings SET month = '2026-10-01', place = 20");
        warnings.run();

        read(id)
                .andExpect(jsonPath("$.about.month").value("2026-12-01"))
                .andExpect(jsonPath("$.about.place").value(2))
                .andExpect(jsonPath("$.about.score").value(0.3))
                .andExpect(jsonPath("$.about.reasons").value(contains("a jump")))
                .andExpect(jsonPath("$.about.last_3_months").value(25))
                .andExpect(jsonPath("$.about.last_12_months").value(40))
                .andExpect(jsonPath("$.about.crashes").value(5))
                .andExpect(jsonPath("$.about.fires").value(6))
                .andExpect(jsonPath("$.about.injured").value(7))
                .andExpect(jsonPath("$.about.status").value("DRAFTED"))
                .andExpect(jsonPath("$.events.length()").value(2));
    }

    @Test
    void aWarningBelongsToTheCaseThatCoversItsModelYear() throws Exception {
        // An older list changes nothing.
        jdbc.update("UPDATE warnings SET month = '2026-10-01', model_year = 2025");
        warnings.run();
        read(id).andExpect(jsonPath("$.about.model_year").value(2026));

        // Nobody has worked on the case yet, so it follows the newer warning.
        jdbc.update("UPDATE warnings SET month = '2026-12-01', model_year = 2025, last_3_months = 25");
        warnings.run();
        read(id)
                .andExpect(jsonPath("$.about.model_year").value(2025))
                .andExpect(jsonPath("$.about.last_3_months").value(25));

        // Now there is a draft about 2025. The case stays as the person has seen it.
        draft(id, AGENTS);
        jdbc.update("UPDATE warnings SET month = '2027-01-01', model_year = 2026, last_3_months = 40");
        warnings.run();
        read(id)
                .andExpect(jsonPath("$.about.model_year").value(2025))
                .andExpect(jsonPath("$.about.last_3_months").value(25));
        assertThat(cases()).isEqualTo(1);

        // The case does not cover 2028, so that is something new.
        jdbc.update("UPDATE warnings SET model_year = 2028, model_years = '[2027, 2028]'");
        warnings.run();
        assertThat(cases()).isEqualTo(2);
    }

    private int cases() {
        return jdbc.queryForObject("SELECT count(*) FROM cases", Integer.class);
    }

    @Test
    void aPersonSeesWhatIsKnownAboutTheWarning() throws Exception {
        read(id)
                .andExpect(jsonPath("$.about.context.model_years").value(contains(2025, 2026)))
                .andExpect(jsonPath("$.about.context.built").value(250000))
                .andExpect(jsonPath("$.about.context.investigation_opened").value("2026-10-01"));
        // Often nothing is known. Then the page gets nothing, and no empty values.
        jdbc.update("UPDATE warnings SET month = '2026-12-01', built = NULL, investigation = NULL");
        warnings.run();
        read(id)
                .andExpect(jsonPath("$.about.context.built").doesNotExist())
                .andExpect(jsonPath("$.about.context.investigation").doesNotExist());
    }

    @Test
    void theAuditTrailRefusesChanges() {
        for (String table : List.of("events", "drafts")) {
            for (String change : List.of("UPDATE %s SET case_id = 1", "DELETE FROM %s", "TRUNCATE %s")) {
                assertThatThrownBy(() -> jdbc.update(change.formatted(table)))
                        .hasMessageContaining(table + " can only grow");
            }
        }
        assertThat(jdbc.queryForObject("SELECT count(*) FROM events", Integer.class)).isEqualTo(1);
    }
}
