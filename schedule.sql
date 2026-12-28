SELECT t.name AS technician, s.slot, c.name AS customer, s.status, d.reason
FROM schedule s
JOIN technicians t ON (t.batch,t.id)=(s.batch,s.tech)
JOIN customers c ON (c.batch,c.id)=(s.batch,s.customer)
JOIN visits v ON (v.batch,v.customer)=(s.batch,s.customer)
JOIN decisions d ON (d.batch,d.customer)=(s.batch,s.customer)
WHERE s.batch = %(batch)s AND v.day = %(day)s
ORDER BY t.id,s.slot;
