package example.catalog.exhibit;

import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class CatalogTest {

    private final Catalog catalog = new Catalog(new InMemoryExhibitRepository());

    @Test
    void searchMatchesTitleAndHandlesBlankQuery() {
        assertThat(this.catalog.search("  蓝色 ")).extracting(Exhibit::id).containsExactly("blue-cube");
        assertThat(this.catalog.search("无匹配")).isEmpty();
        assertThat(this.catalog.search(" ")).hasSize(2);
    }

}
