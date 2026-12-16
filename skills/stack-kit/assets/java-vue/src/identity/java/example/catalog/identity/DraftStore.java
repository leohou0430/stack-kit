package example.catalog.identity;

import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicLong;

import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Service;

@Service
@Profile("identity")
class DraftStore {

    private final Map<String, Draft> drafts = new ConcurrentHashMap<>();

    private final AtomicLong sequence = new AtomicLong();

    Draft create(String owner, String title) {
        String id = "draft-" + this.sequence.incrementAndGet();
        Draft draft = new Draft(id, owner, title);
        this.drafts.put(id, draft);
        return draft;
    }

    List<Draft> list(String owner) {
        return this.drafts.values()
            .stream()
            .filter(draft -> draft.owner().equals(owner))
            .sorted(Comparator.comparing(Draft::id))
            .toList();
    }

    Optional<Draft> find(String owner, String id) {
        return Optional.ofNullable(this.drafts.get(id)).filter(draft -> draft.owner().equals(owner));
    }

}
