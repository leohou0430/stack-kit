package example.catalog.postgresql;

import java.util.NoSuchElementException;

import example.catalog.exhibit.Exhibit;
import org.springframework.context.annotation.Profile;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Service;

@Service
@Profile("postgresql")
class ExhibitWriter {

    private final JdbcClient jdbc;

    ExhibitWriter(JdbcClient jdbc) {
        this.jdbc = jdbc;
    }

    WriteResult create(String requestKey, String title, boolean published) {
        String visibility = published ? "public" : "draft";
        Exhibit inserted = this.jdbc.sql("""
                INSERT INTO exhibit_label (title, published, visibility, request_key)
                VALUES (?, ?, ?, ?)
                ON CONFLICT (request_key) DO NOTHING
                RETURNING id::text AS id, title
                """)
            .params(title, published, visibility, requestKey)
            .query((rs, rowNum) -> new Exhibit(rs.getString("id"), rs.getString("title")))
            .optional()
            .orElse(null);
        if (inserted != null) {
            return new WriteResult(inserted, true);
        }
        Exhibit existing = this.jdbc.sql("SELECT id::text AS id, title FROM exhibit_label WHERE request_key = ?")
            .param(requestKey)
            .query((rs, rowNum) -> new Exhibit(rs.getString("id"), rs.getString("title")))
            .optional()
            .orElseThrow(() -> new NoSuchElementException("Request key vanished"));
        return new WriteResult(existing, false);
    }

    record WriteResult(Exhibit exhibit, boolean created) {
    }

}
