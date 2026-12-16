package example.catalog.exhibit;

import java.util.List;

public interface ExhibitRepository {

    List<Exhibit> findPublished();

}
