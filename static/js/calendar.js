document.addEventListener('DOMContentLoaded', function() {
    const calendarEl = document.getElementById('calendar');
    if (calendarEl) {
        const calendar = new FullCalendar.Calendar(calendarEl, {
            initialView: 'dayGridMonth',
            headerToolbar: {
                left: 'prev,next today',
                center: 'title',
                right: 'dayGridMonth,timeGridWeek,timeGridDay'
            },
            eventClick: function(info) {
                const modal = new bootstrap.Modal(document.getElementById('eventModal'));
                
                document.getElementById('eventTitle').textContent = info.event.title;
                document.getElementById('eventDescription').textContent = 
                    info.event.extendedProps.description || 'No description';
                document.getElementById('eventTime').textContent = 
                    `${info.event.start.toLocaleString()} - ${info.event.end?.toLocaleString() || ''}`;
                document.getElementById('eventLocation').textContent = 
                    info.event.extendedProps.location || 'No location';
                
                modal.show();
            }
        });
        calendar.render();
    }
});