package example.catalog;

import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class CatalogTest {

    @Test
    void searchMatchesTitleAndHandlesBlankQuery() {
        Catalog catalog = new Catalog();
        assertThat(catalog.search("  蓝色 ")).extracting(Catalog.Exhibit::id).containsExactly("blue-cube");
        assertThat(catalog.search("无匹配")).isEmpty();
        assertThat(catalog.search(" ")).hasSize(2);
    }

}
