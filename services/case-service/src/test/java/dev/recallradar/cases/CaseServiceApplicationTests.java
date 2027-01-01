package dev.recallradar.cases;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.hamcrest.Matchers.contains;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.httpBasic;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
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

    private ResultActions draft(long id, int direction, RequestPostProcessor who) throws Exception {
        List<Double> embedding = new ArrayList<>(Collections.nCopies(384, 0.0));
        embedding.set(direction, 1.0);
        String body = """
                {"content": {"case": {"failure": "The camera image is lost."}}, "embedding": %s}"""
                .formatted(embedding);
        return mvc.perform(post("/api/cases/{id}/drafts", id).with(who)
                .contentType(MediaType.APPLICATION_JSON).content(body));
    }

    private ResultActions decide(long id, String decision, int draft, RequestPostProcessor who)
            throws Exception {
        String body = """
                {"decision": "%s", "draft": %d, "note": "Same circuit board"}""".formatted(decision, draft);
        return mvc.perform(post("/api/cases/{id}/decisions", id).with(who).with(csrf())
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
        draft(id, 0, AGENTS).andExpect(status().isOk()).andExpect(jsonPath("$.draft").value(1));
        decide(id, "SEND_BACK", 1, PERSON).andExpect(status().isOk());
        draft(id, 0, AGENTS).andExpect(jsonPath("$.draft").value(2));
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
        draft(id, 0, AGENTS);
        decide(id, "SEND_BACK", 1, PERSON);
        draft(id, 0, AGENTS);

        decide(id, "OPEN", 1, PERSON).andExpect(status().isConflict());
        read(id).andExpect(jsonPath("$.about.status").value("DRAFTED"));
    }

    @Test
    void agentsCannotChangeADecidedCase() throws Exception {
        draft(id, 0, AGENTS);
        decide(id, "CLOSE", 1, PERSON);

        draft(id, 0, AGENTS).andExpect(status().isConflict());
    }

    @Test
    void agentsCannotDecideAndPeopleCannotWriteDrafts() throws Exception {
        draft(id, 0, PERSON).andExpect(status().isForbidden());
        draft(id, 0, AGENTS).andExpect(status().isOk());
        decide(id, "OPEN", 1, AGENTS).andExpect(status().isForbidden());
    }

    @Test
    void strangersSeeNothing() throws Exception {
        mvc.perform(get("/api/cases")).andExpect(status().isUnauthorized());
        mvc.perform(get("/api/session").with(AGENTS)).andExpect(status().isForbidden());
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
    void aDecisionNeedsAReason() throws Exception {
        draft(id, 0, AGENTS);
        mvc.perform(post("/api/cases/{id}/decisions", id).with(PERSON).with(csrf())
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"decision\": \"OPEN\", \"draft\": 1, \"note\": \" \"}"))
                .andExpect(status().isBadRequest());
    }

    @Test
    void decidedCasesWithASimilarFailureAreShown() throws Exception {
        long sister = newCase("MODEL 3", 2);
        long other = newCase("MODEL S", 3);
        for (long one : List.of(id, sister)) {
            draft(one, 0, AGENTS);
        }
        draft(other, 1, AGENTS);
        read(sister).andExpect(jsonPath("$.similar").isEmpty());

        decide(id, "OPEN", 1, PERSON);
        decide(other, "OPEN", 1, PERSON);

        read(sister)
                .andExpect(jsonPath("$.similar.length()").value(1))
                .andExpect(jsonPath("$.similar[0].model").value("MODEL Y"))
                .andExpect(jsonPath("$.similar[0].note").value("Same circuit board"));
    }

    @Test
    void theNextMonthUpdatesACaseButKeepsItsStatus() throws Exception {
        draft(id, 0, AGENTS);
        jdbc.update("UPDATE warnings SET month = '2026-12-01', last_3_months = 25");
        warnings.run();
        warnings.run();

        read(id)
                .andExpect(jsonPath("$.about.last_3_months").value(25))
                .andExpect(jsonPath("$.about.status").value("DRAFTED"))
                .andExpect(jsonPath("$.events.length()").value(2));
    }

    @Test
    void aWarningBelongsToTheCaseThatCoversItsModelYear() throws Exception {
        // Nobody has worked on the case yet, so it follows the newer warning.
        jdbc.update("UPDATE warnings SET month = '2026-12-01', model_year = 2025, last_3_months = 25");
        warnings.run();
        read(id)
                .andExpect(jsonPath("$.about.model_year").value(2025))
                .andExpect(jsonPath("$.about.last_3_months").value(25));

        // Now there is a draft about 2025. The case stays as the person has seen it.
        draft(id, 0, AGENTS);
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
        assertThatThrownBy(() -> jdbc.update("UPDATE events SET actor = 'nobody'"))
                .hasMessageContaining("events can only grow");
        assertThatThrownBy(() -> jdbc.update("DELETE FROM drafts"))
                .hasMessageContaining("drafts can only grow");
        assertThat(jdbc.queryForObject("SELECT count(*) FROM events", Integer.class)).isEqualTo(1);
    }
}
