#!/bin/bash
for i in 1 2 3 4 5 6 7 8 9 10 11 12; do
    echo "Adding willem$i@localhost.localdomain"
    docker exec -ti mailserver setup email add willem$i@localhost.localdomain password123
done
echo "Adding jan@localhost.localdomain"

docker exec -ti mailserver setup email add jan@localhost.localdomain password123
