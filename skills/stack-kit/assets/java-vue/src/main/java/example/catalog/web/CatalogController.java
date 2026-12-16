package example.catalog.web;

import java.util.List;

import example.catalog.exhibit.Catalog;
import example.catalog.exhibit.Exhibit;
import jakarta.validation.constraints.Size;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequiredArgsConstructor
class CatalogController {

    private final Catalog catalog;

    @GetMapping("/api/exhibits")
    CatalogResponse list(@RequestParam(name = "q", defaultValue = "") @Size(max = 100) String query) {
        return new CatalogResponse(this.catalog.search(query));
    }

    record CatalogResponse(List<Exhibit> items) {
    }

}
