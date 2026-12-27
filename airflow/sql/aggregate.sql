SELECT c.issuer, c.subject, c.client_id, e.prosthesis_id,
       count(*) AS movement_count,
       round(avg(e.response_ms), 2)::double precision AS avg_response_ms
FROM telemetry.events e
LEFT JOIN crm.prostheses p USING (prosthesis_id)
LEFT JOIN crm.orders o USING (order_id)
LEFT JOIN crm.clients c USING (client_id)
WHERE e.occurred_at >= %(start)s AND e.occurred_at < %(end)s
GROUP BY c.issuer, c.subject, c.client_id, e.prosthesis_id;
