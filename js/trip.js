
function randOTP(){ return Math.floor(1000 + Math.random()*9000); }

function startTripFlow(){
  const raw = localStorage.getItem('currentBooking');
  if(!raw){ document.getElementById('statusText').innerText='No active booking'; return; }
  const booking = JSON.parse(raw);
  document.getElementById('showPickup').innerText = 'Pickup: ' + booking.pickup;
  document.getElementById('showDrop').innerText = 'Drop: ' + booking.drop;
  const vehicle = booking.vehicle || 'car';
  // random driver info
  const driver = ['Arjun','Ravi','Siddharth','Kiran'][Math.floor(Math.random()*4)];
  document.getElementById('driverName').innerText = driver;
  document.getElementById('vehicleInfo').innerText = vehicle.toUpperCase() + ' • TN-01-AB-' + Math.floor(100+Math.random()*900);
  document.getElementById('otpVal').innerText = randOTP();

  // Stage 1: Captain moving to pickup (ETA countdown 5 seconds for demo)
  let eta = 5; // minutes representation, but we'll countdown seconds for demo
  document.getElementById('etaVal').innerText = eta;
  const marker = document.getElementById('marker');
  const track = document.querySelector('.map-track');
  // animate marker from left 20px to center (80%)
  let start = 20, end = 80;
  let pos = start;
  const moveStep = (end-start)/50;
  const moveInterval = setInterval(()=>{
    pos += moveStep;
    marker.style.left = pos + '%';
  }, 60);

  const etaInterval = setInterval(()=>{
    eta--;
    document.getElementById('etaVal').innerText = eta;
    if(eta<=0){
      clearInterval(etaInterval);
      clearInterval(moveInterval);
      // show waiting message and then start trip progress
      document.getElementById('statusText').innerText = 'Your rider is waiting at pickup';
      setTimeout(()=>{ startRide(); }, 2000);
    }
  }, 1000); // faster demo seconds
}

function startRide(){
  // hide captain card and show trip in progress
  document.getElementById('tripCard').style.display='block';
  document.getElementById('statusText').innerText = 'Trip started';
  // animate trip marker across tripMap
  const tripMarker = document.getElementById('tripMarker');
  let s = 20, e = 90;
  let pos = s;
  const step = (e-s)/80;
  let tripEta = 3;
  document.getElementById('tripEta').innerText = tripEta;
  const tripInterval = setInterval(()=>{
    pos += step;
    tripMarker.style.left = pos + '%';
  }, 80);
  const tripEtaInterval = setInterval(()=>{
    tripEta--;
    document.getElementById('tripEta').innerText = tripEta;
    if(tripEta<=0){
      clearInterval(tripEtaInterval);
      clearInterval(tripInterval);
      // finish trip
      document.getElementById('tripStatus').innerText = 'Arrived at destination';
      setTimeout(()=>{
        document.getElementById('tripCard').style.display='none';
        document.getElementById('completeCard').style.display='block';
        // clear booking
        localStorage.removeItem('currentBooking');
      },1200);
    }
  },1000);
}

// start when page loads
window.onload = function(){ startTripFlow(); }
