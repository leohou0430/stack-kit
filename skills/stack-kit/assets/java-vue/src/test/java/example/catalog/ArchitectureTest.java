package example.catalog;

import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;
import static com.tngtech.archunit.library.dependencies.SlicesRuleDefinition.slices;

@AnalyzeClasses(packages = "example.catalog", importOptions = ImportOption.DoNotIncludeTests.class)
class ArchitectureTest {

    @ArchTest
    static final ArchRule DOMAIN_IS_INDEPENDENT = noClasses().that()
        .resideInAPackage("..exhibit..")
        .should()
        .dependOnClassesThat()
        .resideInAnyPackage("..web..", "..postgresql..", "..identity..", "org.springframework.web..",
                "org.springframework.jdbc..", "org.springframework.security..");

    @ArchTest
    static final ArchRule SLICES_ARE_FREE_OF_CYCLES = slices().matching("example.catalog.(*)..")
        .should()
        .beFreeOfCycles();

}
