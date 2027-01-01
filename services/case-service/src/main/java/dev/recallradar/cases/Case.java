package dev.recallradar.cases;

import com.fasterxml.jackson.annotation.JsonProperty;
import java.time.LocalDate;
import java.util.List;
import tools.jackson.databind.JsonNode;

/**
 * One suspicious part of one vehicle, and where the work on it stands. {@code context} has facts for
 * a person, such as the other model years and an open investigation of the agency.
 */
public record Case(
        long id, String make, String model, int modelYear, String part,
        LocalDate month, int place, double score, List<String> reasons,
        @JsonProperty("last_3_months") int last3Months,
        @JsonProperty("last_12_months") int last12Months,
        int crashes, int fires, int injured,
        Status status, int draft, JsonNode context) {

    public enum Status {
        /** On the list, and nobody has looked at it. */
        NEW,
        /** The agents have written a draft, and a person must decide. */
        DRAFTED,
        /** A person wants a better draft. */
        SENT_BACK,
        /** A person has opened an investigation. */
        OPENED,
        /** A person sees no reason for one. */
        CLOSED
    }

    /** What a person can decide, and where it leads. */
    public enum Decision {
        OPEN(Status.OPENED), CLOSE(Status.CLOSED), SEND_BACK(Status.SENT_BACK);

        final Status status;

        Decision(Status status) {
            this.status = status;
        }
    }
}
