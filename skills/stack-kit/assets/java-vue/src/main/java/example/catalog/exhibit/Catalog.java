package example.catalog.exhibit;

import java.util.List;
import java.util.Locale;

import org.springframework.stereotype.Service;

@Service
public class Catalog {

    private final ExhibitRepository repository;

    Catalog(ExhibitRepository repository) {
        this.repository = repository;
    }

    public List<Exhibit> search(String query) {
        String term = query.strip().toLowerCase(Locale.ROOT);
        return this.repository.findPublished()
            .stream()
            .filter(exhibit -> exhibit.title().toLowerCase(Locale.ROOT).contains(term))
            .toList();
    }

}
