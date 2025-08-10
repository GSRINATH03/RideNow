
function selectVehicle(v){
  document.getElementById('carCard').classList.remove('selected');
  document.getElementById('autoCard').classList.remove('selected');
  document.getElementById('bikeCard').classList.remove('selected');
  document.getElementById(v+'Card').classList.add('selected');
  const hero = document.getElementById('heroImg');
  if(v==='car') hero.src='assets/car.png';
  if(v==='auto') hero.src='assets/auto.png';
  if(v==='bike') hero.src='assets/bike.png';
  localStorage.setItem('selectedVehicle', v);
}

function bookNow(){
  const pickup = document.getElementById('pickup').value.trim();
  const drop = document.getElementById('drop').value.trim();
  if(!pickup || !drop){ alert('Please enter pickup and drop locations'); return; }
  const vehicle = localStorage.getItem('selectedVehicle') || 'car';
  // store booking data
  const booking = {pickup, drop, vehicle, time: Date.now()};
  localStorage.setItem('currentBooking', JSON.stringify(booking));

  // show toast "Your captain is on the way"
  const toast = document.getElementById('toast');
  toast.style.display='block';
  setTimeout(()=>{ toast.style.display='none'; }, 2800);

  // redirect to trip page after short delay
  setTimeout(()=>{ location.href='trip.html'; }, 3000);
}

// default selection
if(!localStorage.getItem('selectedVehicle')) localStorage.setItem('selectedVehicle','car');
