package example.catalog.postgresql;

import java.util.List;

import example.catalog.exhibit.Exhibit;
import example.catalog.exhibit.ExhibitRepository;
import org.springframework.context.annotation.Profile;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;

@Repository
@Profile("postgresql")
class PostgresqlExhibitRepository implements ExhibitRepository {

    private final JdbcClient jdbc;

    PostgresqlExhibitRepository(JdbcClient jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public List<Exhibit> findPublished() {
        return this.jdbc.sql("SELECT id::text AS id, title FROM exhibit_label WHERE visibility = 'public' ORDER BY id")
            .query((rs, rowNum) -> new Exhibit(rs.getString("id"), rs.getString("title")))
            .list();
    }

}
