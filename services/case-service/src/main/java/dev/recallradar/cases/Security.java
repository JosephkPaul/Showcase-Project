package dev.recallradar.cases;

import jakarta.servlet.DispatcherType;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.crypto.factory.PasswordEncoderFactories;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.HttpStatusEntryPoint;
import org.springframework.security.web.authentication.logout.HttpStatusReturningLogoutSuccessHandler;

/** People decide and agents write drafts. Neither can do the job of the other. */
@Configuration
class Security {

    private static final String DRAFTS = "/api/cases/*/drafts";

    @Bean
    SecurityFilterChain rules(HttpSecurity http) throws Exception {
        return http
                .authorizeHttpRequests(ask -> ask
                        // A second look at our own error pages would turn every "500" into a "403".
                        .dispatcherTypeMatchers(DispatcherType.ERROR).permitAll()
                        .requestMatchers("/actuator/health/**").permitAll()
                        .requestMatchers(HttpMethod.POST, DRAFTS).hasRole("AGENT")
                        .requestMatchers(HttpMethod.POST, "/api/cases/*/decisions").hasRole("INVESTIGATOR")
                        .requestMatchers(HttpMethod.GET, "/api/session").hasRole("INVESTIGATOR")
                        .requestMatchers(HttpMethod.GET, "/api/cases", "/api/cases/*").authenticated()
                        .anyRequest().denyAll())
                // Another website could use the cookie of a person. The agents have no cookie.
                .csrf(csrf -> csrf.spa().ignoringRequestMatchers(DRAFTS))
                .httpBasic(basic -> basic.authenticationEntryPoint(unauthorized()))
                .formLogin(form -> form
                        .loginProcessingUrl("/api/login")
                        .successHandler((request, response, who) -> response.setStatus(204))
                        .failureHandler((request, response, problem) -> response.setStatus(401)))
                .logout(logout -> logout
                        .logoutUrl("/api/logout")
                        .logoutSuccessHandler(new HttpStatusReturningLogoutSuccessHandler(HttpStatus.NO_CONTENT)))
                // Otherwise every refused request would leave a session in the database.
                .requestCache(cache -> cache.disable())
                .exceptionHandling(problems -> problems.authenticationEntryPoint(unauthorized()))
                .build();
    }

    /** Only "401". The usual answer would open a password window of the browser. */
    private static HttpStatusEntryPoint unauthorized() {
        return new HttpStatusEntryPoint(HttpStatus.UNAUTHORIZED);
    }

    @Bean
    PasswordEncoder encoder() {
        return PasswordEncoderFactories.createDelegatingPasswordEncoder();
    }

    /** Enough for one team. A company would connect its own sign-in with OpenID Connect here. */
    @Bean
    UserDetailsService users(
            PasswordEncoder encoder,
            @Value("${recall-radar.investigator-password}") String investigator,
            @Value("${recall-radar.agent-password}") String agent) {
        return new InMemoryUserDetailsManager(
                User.withUsername("investigator").password(encoder.encode(investigator)).roles("INVESTIGATOR").build(),
                User.withUsername("agents").password(encoder.encode(agent)).roles("AGENT").build());
    }
}
