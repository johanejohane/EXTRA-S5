package com.app.controller;

import java.io.IOException;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;

import org.springframework.context.ApplicationContext;

import com.app.dto.PatientApiDto;
import com.app.dto.PatientDto;
import com.app.helper.ApiKeyHelper;
import com.app.helper.CdnHelper;
import com.app.helper.PatientHelper;
import com.app.helper.SessionKeys;
import com.app.helper.WebHelper;
import com.app.model.Patient;
import com.app.service.EmailDejaUtiliseException;
import com.app.service.PatientService;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import com.app.messaging.MessageHandler;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import johane.annotation.Auth;
import johane.annotation.MonController;
import johane.annotation.RestController;
import johane.annotation.UrlMapping;
import johane.util.ModAndView;

/** CRUD des patients : réservé aux médecins. */
@MonController
public class PatientController {
    private static final Logger LOG = LoggerFactory.getLogger(PatientController.class);

    private static final Map<String, String> MESSAGES = Map.of(
            "cree", "Patient créé avec succès.",
            "modifie", "Patient modifié avec succès.",
            "supprime", "Patient supprimé avec succès.");

    // ---------- Liste ----------

    @Auth(roles = SessionKeys.ROLE_MEDECIN)
    @UrlMapping("/patients")
    public ModAndView lister(ApplicationContext ctx, String success) {
        ModAndView mav = new ModAndView("listePatient", null);
        mav.addValue("patients", ctx.getBean(PatientService.class).getAllPatients());
        String message = success == null ? null : MESSAGES.get(success); // on n'affiche jamais le paramètre brut
        if (message != null) {
            mav.addValue("message", message);
        }
        return mav;
    }

    // ---------- Create ----------

    @Auth(roles = SessionKeys.ROLE_MEDECIN)
    @UrlMapping("/patients/nouveau")
    public ModAndView nouveau() {
        return formulaire(new PatientDto(), true, new LinkedHashMap<>());
    }

    @Auth(roles = SessionKeys.ROLE_MEDECIN)
    @UrlMapping(value = "/patients/creer", method = "POST")
    public ModAndView creer(PatientDto dto, ApplicationContext ctx,
            HttpServletRequest request, HttpServletResponse response) throws IOException {

        PatientHelper.normaliser(dto);
        Map<String, String> erreurs = PatientHelper.valider(dto, true);

        if (erreurs.isEmpty()) {
            try {
                // ctx.getBean(PatientService.class).creer(dto);
                int patientId = ctx.getBean(PatientService.class).creer(dto); // transaction validée au retour
                notifierCreation(ctx, patientId);
                WebHelper.redirect(request, response, "/patients?success=cree");
                return null;
            } catch (EmailDejaUtiliseException e) {
                erreurs.put("email", "Cet email est déjà utilisé.");
            }
        }
        return formulaire(dto, true, erreurs); // on réaffiche le formulaire avec les erreurs
    }

    // ---------- Update ----------
        /**
     * Producer : annonce le nouveau patient dans la file RabbitMQ (qrgen en génère le QR code).
     * Un broker arrêté ne doit jamais empêcher la création : on journalise, et « synchro » rattrapera.
     */
    private void notifierCreation(ApplicationContext ctx, int patientId) {
        String queue = ctx.getEnvironment().getProperty("rabbitmq.queue", "patients");
        try {
            ctx.getBean(MessageHandler.class).send(queue, Map.of("id", patientId));
        } catch (RuntimeException e) {
            LOG.error("Patient {} créé mais message non envoyé à la file '{}' : {}", patientId, queue, e.toString());
        }
    }

    @Auth(roles = SessionKeys.ROLE_MEDECIN)
    @UrlMapping("/patients/modifier")
    public ModAndView modifierForm(ApplicationContext ctx, int id, HttpServletResponse response)
            throws IOException {
        Optional<Patient> patient = ctx.getBean(PatientService.class).getPatient(id);
        if (patient.isEmpty()) {
            response.sendError(HttpServletResponse.SC_NOT_FOUND, "Patient introuvable");
            return null;
        }
        return formulaire(PatientHelper.versDto(patient.get()), false, new LinkedHashMap<>());
    }

    @Auth(roles = SessionKeys.ROLE_MEDECIN)
    @UrlMapping(value = "/patients/modifier", method = "POST")
    public ModAndView modifier(PatientDto dto, ApplicationContext ctx,
            HttpServletRequest request, HttpServletResponse response) throws IOException {

        if (dto.getId() == null) {
            response.sendError(HttpServletResponse.SC_BAD_REQUEST, "Identifiant manquant");
            return null;
        }
        PatientHelper.normaliser(dto);
        Map<String, String> erreurs = PatientHelper.valider(dto, false);

        if (erreurs.isEmpty()) {
            try {
                ctx.getBean(PatientService.class).modifier(dto);
                WebHelper.redirect(request, response, "/patients?success=modifie");
                return null;
            } catch (EmailDejaUtiliseException e) {
                erreurs.put("email", "Cet email est déjà utilisé.");
            } catch (IllegalArgumentException e) { // patient introuvable
                response.sendError(HttpServletResponse.SC_NOT_FOUND, "Patient introuvable");
                return null;
            }
        }
        return formulaire(dto, false, erreurs);
    }

    // ---------- Delete (simple pour l'instant) ----------

    @Auth(roles = SessionKeys.ROLE_MEDECIN)
    @UrlMapping(value = "/patients/supprimer", method = "POST")
    public void supprimer(ApplicationContext ctx, int id,
            HttpServletRequest request, HttpServletResponse response) throws IOException {
        ctx.getBean(PatientService.class).supprimer(id);
        WebHelper.redirect(request, response, "/patients?success=supprime");
    }

    // ---------- Read ----------

    @Auth(roles = SessionKeys.ROLE_MEDECIN)
    @UrlMapping("/patients/detail")
    public ModAndView detail(ApplicationContext ctx, int id, HttpServletResponse response) throws IOException {
        Optional<Patient> patient = ctx.getBean(PatientService.class).getPatient(id);
        if (patient.isEmpty()) {
            response.sendError(HttpServletResponse.SC_NOT_FOUND, "Patient introuvable");
            return null;
        }
        ModAndView mav = new ModAndView("detailPatient", null);
        mav.addValue("patient", patient.get());
        // URL du QR code sur le CDN :
        // http://{cdn.base-url}/patient/{id}/qrcode/{id}-qrcode.jpeg
        String cdnBaseUrl = ctx.getEnvironment().getProperty("cdn.base-url");
        mav.addValue("qrUrl", CdnHelper.qrCodeUrl(cdnBaseUrl, patient.get().getId()));
        return mav;
    }

    // ---------- API JSON (clé X-API-Key, pas de session) ----------
    /** Pour le programme autonome : liste de tous les patients. */
    @RestController
    @UrlMapping("/api/patients/getAll")
    public List<PatientApiDto> getAll(ApplicationContext ctx, HttpServletRequest request,
            HttpServletResponse response) throws IOException {
        if (!ApiKeyHelper.verifier(ctx, request, response)) {
            return null;
        }
        return ctx.getBean(PatientService.class).getAll();
    }

    /** Pour la page PHP ouverte depuis le QR code : un patient par son id. */
    @RestController
    @UrlMapping("/api/patients/findById")
    public PatientApiDto findById(ApplicationContext ctx, int id, HttpServletRequest request,
            HttpServletResponse response) throws IOException {
        if (!ApiKeyHelper.verifier(ctx, request, response)) {
            return null;
        }
        Optional<PatientApiDto> patient = ctx.getBean(PatientService.class).findById(id);
        if (patient.isEmpty()) {
            response.sendError(HttpServletResponse.SC_NOT_FOUND, "Patient introuvable");
            return null;
        }
        return patient.get();
    }

    // ---------- commun ----------

    private ModAndView formulaire(PatientDto dto, boolean creation, Map<String, String> erreurs) {
        ModAndView mav = new ModAndView("formPatient", null);
        mav.addValue("patient", dto);
        mav.addValue("creation", creation);
        mav.addValue("errors", erreurs);
        mav.addValue("action", creation ? "/patients/creer" : "/patients/modifier");
        return mav;
    }
}
