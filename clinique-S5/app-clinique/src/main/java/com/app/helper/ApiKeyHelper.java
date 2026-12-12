package com.app.helper;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;

import org.springframework.context.ApplicationContext;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

/** Protège les routes /api/... : l'appelant (programme autonome, page PHP) n'a pas de session, il envoie une clé. */
public final class ApiKeyHelper {

    public static final String HEADER = "X-API-Key";

    private ApiKeyHelper() {
    }

    /** Vrai si la clé reçue est la bonne ; sinon envoie 401 et renvoie faux (le controller doit s'arrêter). */
    public static boolean verifier(ApplicationContext ctx, HttpServletRequest request, HttpServletResponse response)
            throws IOException {
        String attendue = ctx.getEnvironment().getProperty("api.key");
        String recue = request.getHeader(HEADER);

        boolean valide = attendue != null && !attendue.isBlank() && recue != null
                && MessageDigest.isEqual(attendue.getBytes(StandardCharsets.UTF_8),
                        recue.getBytes(StandardCharsets.UTF_8));
        if (!valide) {
            response.sendError(HttpServletResponse.SC_UNAUTHORIZED, "Clé d'API invalide ou manquante");
        }
        return valide;
    }
}