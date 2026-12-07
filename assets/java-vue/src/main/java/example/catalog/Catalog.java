package example.catalog;

import java.util.List;
import java.util.Locale;

import org.springframework.stereotype.Service;

@Service
class Catalog {

    private static final List<Exhibit> EXHIBITS = List.of(new Exhibit("blue-cube", "蓝色立方体"),
            new Exhibit("paper-moon", "纸月亮"));

    List<Exhibit> search(String query) {
        String term = query.strip().toLowerCase(Locale.ROOT);
        return EXHIBITS.stream().filter(exhibit -> exhibit.title().toLowerCase(Locale.ROOT).contains(term)).toList();
    }

    record Exhibit(String id, String title) {
    }

}
