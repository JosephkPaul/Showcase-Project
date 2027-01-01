package dev.recallradar.cases;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertTimeout;

import java.time.Duration;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.SpringBootTest.WebEnvironment;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.client.RestTestClient;
import org.springframework.util.LinkedMultiValueMap;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.postgresql.PostgreSQLContainer;
import org.testcontainers.utility.DockerImageName;

/** Real requests over the network. MockMvc changes the sign-in, so it cannot test these things. */
@SpringBootTest(
        webEnvironment = WebEnvironment.RANDOM_PORT,
        properties = {"INVESTIGATOR_PASSWORD=for-tests", "AGENT_PASSWORD=for-tests-too"})
@Testcontainers
class RunningServiceTests {

    @Container
    @ServiceConnection
    static final PostgreSQLContainer POSTGRES = new PostgreSQLContainer(
            DockerImageName.parse("pgvector/pgvector:pg17").asCompatibleSubstituteFor("postgres"));

    @LocalServerPort
    private int port;

    @Autowired
    private JdbcTemplate jdbc;

    @Test
    void saysSoonThatTheDatabaseIsFrozen() throws Exception {
        var docker = POSTGRES.getDockerClient();
        docker.pauseContainerCmd(POSTGRES.getContainerId()).exec();
        try {
            assertTimeout(Duration.ofSeconds(5), () -> browser().get().uri("/actuator/health/readiness")
                    .exchange().expectStatus().isEqualTo(503));
            browser().get().uri("/actuator/health/liveness").exchange().expectStatus().isOk();
            // Not "you may not do this", because it is not the fault of the person.
            browser().get().uri("/api/cases").headers(ask -> ask.setBasicAuth("agents", "for-tests-too"))
                    .exchange().expectStatus().isEqualTo(500);
        } finally {
            docker.unpauseContainerCmd(POSTGRES.getContainerId()).exec();
        }
        browser().get().uri("/actuator/health/readiness").exchange().expectStatus().isOk();
    }

    @Test
    void everyCopyOfTheServiceKnowsWhoIsSignedIn() {
        var proof = proof();
        assertThat(sessions()).as("a stranger must not be able to fill the table").isZero();

        var session = signIn(proof);
        assertThat(sessions()).as("in the table that all copies share").isEqualTo(1);
        browser().get().uri("/api/session").cookie("SESSION", session).exchange().expectStatus().isOk();

        jdbc.update("DELETE FROM spring_session");
        browser().get().uri("/api/session").cookie("SESSION", session).exchange().expectStatus().isUnauthorized();
    }

    @Test
    void afterTheSignOutNobodyCanUseTheCookie() {
        var proof = proof();
        var session = signIn(proof);
        // Spring would like to send a browser to another page, and we have none.
        browser().post().uri("/api/logout").cookie("SESSION", session).accept(MediaType.TEXT_HTML)
                .cookie("XSRF-TOKEN", proof).header("X-XSRF-TOKEN", proof)
                .exchange().expectStatus().isNoContent();
        browser().get().uri("/api/session").cookie("SESSION", session).exchange().expectStatus().isUnauthorized();
        assertThat(sessions()).isZero();
    }

    /** What another website cannot know. */
    private String proof() {
        return cookie(browser().get().uri("/api/session").exchange().expectStatus().isUnauthorized(), "XSRF-TOKEN");
    }

    private String signIn(String proof) {
        var form = new LinkedMultiValueMap<>(Map.of(
                "username", List.of("investigator"), "password", List.of("for-tests")));
        return cookie(browser().post().uri("/api/login").body(form)
                .cookie("XSRF-TOKEN", proof).header("X-XSRF-TOKEN", proof)
                .exchange().expectStatus().isNoContent(), "SESSION");
    }

    private RestTestClient browser() {
        return RestTestClient.bindToServer().baseUrl("http://localhost:" + port).build();
    }

    private static String cookie(RestTestClient.ResponseSpec answer, String name) {
        return answer.returnResult().getResponseCookies().getFirst(name).getValue();
    }

    private int sessions() {
        return jdbc.queryForObject("SELECT count(*) FROM spring_session", int.class);
    }
}
