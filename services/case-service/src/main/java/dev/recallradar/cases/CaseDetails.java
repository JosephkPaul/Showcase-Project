package dev.recallradar.cases;

import java.time.OffsetDateTime;
import java.util.List;
import tools.jackson.databind.JsonNode;

/** All that the page of one case shows. {@code content} is the newest draft, or null. */
public record CaseDetails(Case about, JsonNode content, List<Event> events, List<Similar> similar) {

    public record Event(OffsetDateTime at, String actor, String action, int draft, String note) {}

    /** Another case with a similar failure that a person has already decided. */
    public record Similar(
            long id, String make, String model, int modelYear, String part, String status,
            String failure, String note, double likeness) {}
}
