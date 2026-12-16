package example.catalog.postgresql;

import example.catalog.exhibit.Exhibit;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import org.springframework.context.annotation.Profile;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;

@RestController
@Profile("postgresql")
class ExhibitWriteController {

    private final ExhibitWriter writer;

    ExhibitWriteController(ExhibitWriter writer) {
        this.writer = writer;
    }

    @PostMapping("/api/exhibits")
    ResponseEntity<Exhibit> create(
            @RequestHeader("Idempotency-Key") @Pattern(regexp = "[A-Za-z0-9._-]{8,100}") String requestKey,
            @Valid @RequestBody CreateExhibit request) {
        ExhibitWriter.WriteResult result = this.writer.create(requestKey, request.title(), request.published());
        return ResponseEntity.status(result.created() ? HttpStatus.CREATED : HttpStatus.OK).body(result.exhibit());
    }

    record CreateExhibit(@NotBlank @Size(max = 100) String title, boolean published) {
    }

}
