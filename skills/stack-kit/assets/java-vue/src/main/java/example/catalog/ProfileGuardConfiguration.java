package example.catalog;

import org.springframework.beans.factory.config.BeanFactoryPostProcessor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.util.Assert;
import org.springframework.util.ClassUtils;

@Configuration(proxyBeanMethods = false)
class ProfileGuardConfiguration {

    @Bean
    static BeanFactoryPostProcessor requireProfileCapabilities(Environment environment) {
        return factory -> {
            require(environment, "postgresql", "example.catalog.postgresql.PostgresqlConfiguration");
            require(environment, "identity", "example.catalog.identity.IdentityConfiguration");
        };
    }

    private static void require(Environment environment, String profile, String capability) {
        for (String active : environment.getActiveProfiles()) {
            if (active.equals(profile)) {
                Assert.state(ClassUtils.isPresent(capability, ProfileGuardConfiguration.class.getClassLoader()),
                        "Profile " + profile + " requires " + capability + "; use the matching Maven profile package");
            }
        }
    }

}
