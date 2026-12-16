package example.catalog.exhibit;

import java.util.List;

import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Repository;

@Repository
@Profile("!postgresql")
class InMemoryExhibitRepository implements ExhibitRepository {

    private static final List<Exhibit> EXHIBITS = List.of(new Exhibit("blue-cube", "蓝色立方体"),
            new Exhibit("paper-moon", "纸月亮"));

    @Override
    public List<Exhibit> findPublished() {
        return EXHIBITS;
    }

}
