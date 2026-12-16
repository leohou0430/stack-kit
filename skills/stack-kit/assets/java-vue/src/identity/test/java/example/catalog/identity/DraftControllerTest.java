package example.catalog.identity;

import java.util.regex.Matcher;
import java.util.regex.Pattern;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.http.MediaType;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest(properties = "APP_JWT_SECRET=synthetic-identity-test-secret-0123456789")
@ActiveProfiles("identity")
@AutoConfigureMockMvc
class DraftControllerTest {

    private static final Pattern ID = Pattern.compile("\"id\":\"([^\"]+)\"");

    @Autowired
    private MockMvc mvc;

    @Test
    void anonymousDraftRequestsAreRejected() throws Exception {
        this.mvc.perform(get("/api/drafts")).andExpect(status().isUnauthorized());
    }

    @Test
    void draftsAreIsolatedBySubject() throws Exception {
        String created = this.mvc
            .perform(post("/api/drafts").with(jwt().jwt(jwt -> jwt.subject("alice")))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"title\":\"合成草稿\"}"))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.owner").value("alice"))
            .andReturn()
            .getResponse()
            .getContentAsString();
        Matcher matcher = ID.matcher(created);
        org.assertj.core.api.Assertions.assertThat(matcher.find()).isTrue();
        String id = matcher.group(1);

        this.mvc.perform(get("/api/drafts").with(jwt().jwt(jwt -> jwt.subject("alice"))))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$[0].id").value(id));
        this.mvc.perform(get("/api/drafts").with(jwt().jwt(jwt -> jwt.subject("bob"))))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$").isEmpty());
        this.mvc.perform(get("/api/drafts/" + id).with(jwt().jwt(jwt -> jwt.subject("bob"))))
            .andExpect(status().isNotFound())
            .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_PROBLEM_JSON));
        this.mvc.perform(get("/api/drafts/" + id).with(jwt().jwt(jwt -> jwt.subject("alice"))))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.title").value("合成草稿"));
    }

    @Test
    void invalidDraftBodyIsRejectedAndCatalogStaysPublic() throws Exception {
        this.mvc
            .perform(post("/api/drafts").with(jwt().jwt(jwt -> jwt.subject("alice")))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"title\":\"\"}"))
            .andExpect(status().isBadRequest())
            .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_PROBLEM_JSON));
        this.mvc.perform(get("/api/exhibits"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.items[0].id").value("blue-cube"));
    }

}
