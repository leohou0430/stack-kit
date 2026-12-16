package example.catalog.identity;

import java.util.List;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import org.springframework.context.annotation.Profile;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/drafts")
@Profile("identity")
class DraftController {

    private final DraftStore store;

    DraftController(DraftStore store) {
        this.store = store;
    }

    @GetMapping
    List<Draft> list(@AuthenticationPrincipal Jwt jwt) {
        return this.store.list(jwt.getSubject());
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    Draft create(@AuthenticationPrincipal Jwt jwt, @Valid @RequestBody CreateDraft request) {
        return this.store.create(jwt.getSubject(), request.title());
    }

    @GetMapping("/{id}")
    Draft get(@AuthenticationPrincipal Jwt jwt, @PathVariable String id) {
        return this.store.find(jwt.getSubject(), id)
            .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Draft not found"));
    }

    record CreateDraft(@NotBlank @Size(max = 100) String title) {
    }

}
