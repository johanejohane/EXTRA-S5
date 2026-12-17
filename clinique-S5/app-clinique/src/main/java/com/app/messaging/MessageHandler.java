package com.app.messaging;

import org.springframework.amqp.core.Queue;
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.beans.factory.DisposableBean;
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

/**
Producer RabbitMQ : envoie des messages JSON dans une file.
La connexion est ouverte au premier envoi (pas au démarrage) : l'application démarre même si
RabbitMQ est arrêté. La connexion est fermée à l'arrêt de l'application (DisposableBean).
Réglages : rabbitmq.host / port / username / password dans app.properties.
 */
@Component
public class MessageHandler implements DisposableBean {

    private final CachingConnectionFactory connectionFactory;
    private final RabbitTemplate rabbitTemplate;
    private final RabbitAdmin rabbitAdmin;

    public MessageHandler(Environment env) {
        connectionFactory = new CachingConnectionFactory(
                env.getProperty("rabbitmq.host", "localhost"),
                env.getProperty("rabbitmq.port", Integer.class, 5672));
        connectionFactory.setUsername(env.getProperty("rabbitmq.username", "guest"));
        connectionFactory.setPassword(env.getProperty("rabbitmq.password", "guest"));
        connectionFactory.setConnectionTimeout(3000); // RabbitMQ éteint : on n'attend pas 60 s dans la requête HTTP

        rabbitAdmin = new RabbitAdmin(connectionFactory);
        rabbitTemplate = new RabbitTemplate(connectionFactory);
        // JSON (et non la sérialisation Java par défaut) : lisible par le consumer Python
        rabbitTemplate.setMessageConverter(new Jackson2JsonMessageConverter());
    }

    /**
    Envoie le message dans la file (créée si elle n'existe pas : durable).
    Lève une AmqpException (RuntimeException) si RabbitMQ est injoignable.
     */
    public void send(String queue, Object message) {
        rabbitAdmin.declareQueue(new Queue(queue, true)); // durable, non exclusive, sans auto-suppression
        rabbitTemplate.convertAndSend(queue, message);    // exchange par défaut : routing key = nom de la file
    }

    @Override
    public void destroy() {
        connectionFactory.destroy();
    }
}