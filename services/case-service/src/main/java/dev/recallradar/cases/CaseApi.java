package dev.recallradar.cases;

import dev.recallradar.cases.Case.Decision;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import java.security.Principal;
import java.util.List;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import tools.jackson.databind.JsonNode;

@RestController
@RequestMapping("/api")
class CaseApi {

    record NewDraft(
            @NotNull JsonNode content,
            @NotNull @Size(min = 384, max = 384) List<Double> embedding) {}

    record NewDecision(
            @NotNull Decision decision, int draft, @NotBlank @Size(max = 2000) String note) {}

    private final Cases cases;

    CaseApi(Cases cases) {
        this.cases = cases;
    }

    @GetMapping("/session")
    Map<String, String> session(Principal person) {
        return Map.of("name", person.getName());
    }

    @GetMapping("/cases")
    List<Case> all() {
        return cases.all();
    }

    @GetMapping("/cases/{id}")
    CaseDetails one(@PathVariable long id) {
        return cases.one(id);
    }

    @PostMapping("/cases/{id}/drafts")
    Map<String, Integer> addDraft(
            @PathVariable long id, @Valid @RequestBody NewDraft draft, Principal agent) {
        int number = cases.addDraft(id, agent.getName(), draft.content(), draft.embedding());
        return Map.of("draft", number);
    }

    @PostMapping("/cases/{id}/decisions")
    CaseDetails decide(
            @PathVariable long id, @Valid @RequestBody NewDecision made, Principal person) {
        cases.decide(id, person.getName(), made.decision(), made.draft(), made.note());
        return cases.one(id);
    }

    @ExceptionHandler
    ProblemDetail notFound(Cases.NotFound problem) {
        return ProblemDetail.forStatusAndDetail(HttpStatus.NOT_FOUND, "There is no such case");
    }

    @ExceptionHandler
    ProblemDetail conflict(Cases.Conflict problem) {
        return ProblemDetail.forStatusAndDetail(
                HttpStatus.CONFLICT, "This case has changed in the meantime. Please read it again");
    }
}
