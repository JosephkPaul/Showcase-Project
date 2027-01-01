FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /src
COPY pom.xml .
RUN mvn -q -B dependency:go-offline
COPY src ./src
# Tests run in CI, where they can start a real database.
RUN mvn -q -B package -DskipTests

FROM eclipse-temurin:21-jre-alpine
# Holes in the operating system are repaired every day, but this image is built less often.
RUN apk upgrade --no-cache
WORKDIR /srv
COPY --from=build /src/target/case-service.jar app.jar
USER nobody
EXPOSE 8080
# Monitoring is off until someone sets the OTEL_ variables, as deploy/monitoring.yml does.
ENV OTEL_SDK_DISABLED=true
CMD ["java", "-jar", "app.jar"]
