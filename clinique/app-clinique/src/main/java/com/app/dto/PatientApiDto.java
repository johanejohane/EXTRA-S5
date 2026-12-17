package com.app.dto;

import com.app.model.Patient;

/** Ce que l'API JSON expose d'un patient (pas de mot de passe, pas de LocalDateTime : date déjà formatée). */
public class PatientApiDto {
    private Integer id;
    private String nom;
    private String email;
    private String dateCreation;

public static  PatientApiDto from(Patient patient)
{
    PatientApiDto dto = new PatientApiDto();
    dto.id = patient.getId();
    dto.nom = patient.getNom();
    dto.email = patient.getEmail();
    dto.dateCreation = patient.getDateCreationFormatee();
    return dto;
}


    public Integer getId() {
        return id;
    }
    public void setId(Integer id) {
        this.id = id;
    }
    public String getNom() {
        return nom;
    }
    public void setNom(String nom) {
        this.nom = nom;
    }
    public String getEmail() {
        return email;
    }
    public void setEmail(String email) {
        this.email = email;
    }
    public String getDateCreation() {
        return dateCreation;
    }
    public void setDateCreation(String dateCreation) {
        this.dateCreation = dateCreation;
    }
}
