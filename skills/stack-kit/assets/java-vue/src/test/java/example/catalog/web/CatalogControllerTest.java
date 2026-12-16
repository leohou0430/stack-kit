package example.catalog.web;

import java.util.List;

import example.catalog.exhibit.Catalog;
import example.catalog.exhibit.Exhibit;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import static org.mockito.BDDMockito.given;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@WebMvcTest(CatalogController.class)
class CatalogControllerTest {

    @Autowired
    private MockMvc mvc;

    @MockitoBean
    private Catalog catalog;

    @Test
    void returnsMatchingExhibits() throws Exception {
        given(this.catalog.search("蓝色")).willReturn(List.of(new Exhibit("blue-cube", "蓝色立方体")));
        this.mvc.perform(get("/api/exhibits").param("q", "蓝色"))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_JSON))
            .andExpect(jsonPath("$.items[0].id").value("blue-cube"));
    }

    @Test
    void rejectsAnOverlongQueryAsProblemDetail() throws Exception {
        this.mvc.perform(get("/api/exhibits").param("q", "a".repeat(101)))
            .andExpect(status().isBadRequest())
            .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_PROBLEM_JSON))
            .andExpect(jsonPath("$.status").value(400))
            .andExpect(jsonPath("$.title").value("Bad Request"));
    }

}
