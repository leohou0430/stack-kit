package example.catalog;

import java.util.List;

import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequiredArgsConstructor
class CatalogController {

    private final Catalog catalog;

    @GetMapping("/api/exhibits")
    CatalogResponse list(@RequestParam(name = "q", defaultValue = "") String query) {
        return new CatalogResponse(this.catalog.search(query));
    }

    record CatalogResponse(List<Catalog.Exhibit> items) {
    }

}
