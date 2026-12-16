package example.catalog.postgresql;

import java.util.List;

import org.springframework.beans.factory.config.BeanFactoryPostProcessor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.core.env.Environment;
import org.springframework.util.Assert;

@Configuration(proxyBeanMethods = false)
@Profile("postgresql")
class PostgresqlConfiguration {

    @Bean
    static BeanFactoryPostProcessor requireMigration(Environment environment) {
        return factory -> {
            Assert.state(factory.containsBeanDefinition("flywayInitializer"),
                    "Missing flywayInitializer, use the PostgreSQL package with migrations enabled");
            for (String key : List.of("APP_DB_URL", "APP_DB_USER", "APP_DB_PASSWORD")) {
                Assert.hasText(environment.getProperty(key), "Missing " + key);
            }
        };
    }

}
